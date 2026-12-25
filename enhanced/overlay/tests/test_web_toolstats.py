"""The desktop shell and web share a settings page; check its controls in real Chromium."""
from __future__ import annotations

import json
import time

import test_web_timeline as timeline
from freehand import session
from freehand.runtime import calltrace
from test_toolstats import event, log

page = timeline.page


def test_local_report_changes_period_and_exports_only_summary(tmp_path, page):
    page.eval("freehandLanguage('zh'); void openSettings('defaults')")
    page.wait_for("document.querySelector('button[data-tab=toolstats]')?.textContent === '工具调用分析'")
    page.eval("document.querySelector('button[data-tab=toolstats]').click()")
    page.wait_for("!!document.querySelector('.ta-body .empty')")
    assert page.eval("document.querySelector('.ta-export').disabled")
    assert not page.eval("document.querySelector('.ta-history').checked")
    d = session.create(tmp_path, interactive=True)
    log(calltrace.trace_dir(d) / 'tools.jsonl', event(1, 'launch', program='python'),
        event(2, 'input', sent=True), event(3, 'input', sent=True), event(4, 'poll'),
        event(5, 'bash', terminal=None, status='ok', program='python'))
    page.eval("document.querySelector('.ta-refresh').click()")
    page.wait_for("document.querySelector('.ta-tip')?.textContent.includes('python')")
    assert page.eval("document.querySelector('.ta-cards').innerText.includes('纯空轮询 Token')")
    assert page.eval("document.querySelector('.ta-body').innerText.includes('进程复用')")
    assert not page.eval("document.querySelector('.ta-body').innerText.includes('undefined')")
    page.eval("const period = document.querySelector('.ta-days'); period.value = '30'; "
              "period.dispatchEvent(new Event('change')); true")
    page.wait_for("!!document.querySelector('.ta-cards') && !document.querySelector('.ta-export').disabled")
    page.eval("URL.createObjectURL = b => {window.taBlob = b; return 'blob:mock'}; "
              "HTMLAnchorElement.prototype.click = () => {}; document.querySelector('.ta-export').click()")
    report = json.loads(page.eval('window.taBlob.text()'))
    assert report['days'] == 30 and report['total']['multi_input'] == 1 and report['total']['empty_tokens'] == 17
    assert 'processes' not in report
    page.eval("document.querySelector('button[data-tab=defaults]').click()")
    page.wait_for("!document.querySelector('.ta')")


def test_local_audit_shows_journal_coverage_and_exports_only_aggregates(tmp_path, page):
    d = session.create(tmp_path, interactive=True, overrides={'tool_metrics': True})
    trace = calltrace.trace_dir(d)
    now = time.time()
    log(trace / 'requests.jsonl', dict(kind='request', ts=now - 10))
    for i in range(1, 3):
        log(d / 'log' / 'journal.jsonl', dict(ts=now, kind='model_call', request=i, output_tokens=10),
            dict(ts=now, kind='tool_call', turn=i, tool='bash', args=json.dumps(dict(command='cat private-text'))),
            dict(ts=now, kind='tool_result', exit_code=2 - i))
    log(trace / 'tools.jsonl', event(2, 'bash', status='ok', terminal=None))
    log(trace / 'tool-batches.jsonl', dict(ts=now, turn=2, proposed=2, dispatched=1, written=1))
    page.eval("freehandLanguage('zh'); void openSettings('defaults')")
    page.wait_for("!!document.querySelector('button[data-tab=toolstats]')")
    page.eval("document.querySelector('button[data-tab=toolstats]').click()")
    page.wait_for("document.querySelector('.ta-quality')?.innerText.includes('未读取会话日志')")
    assert page.eval("document.querySelector('.ta-quality').innerText.includes('未分派')")
    page.eval("document.querySelector('.ta-history').click()")
    page.wait_for("document.querySelector('.ta-quality')?.innerText.includes('50.0%')")
    body = page.eval("document.querySelector('.ta-body').innerText")
    for text in ('样本完整性', '行为分析', '文件读取', '重复命令与重试', '异常恢复链'):
        assert text in body
    assert 'undefined' not in body and 'NaN' not in body
    page.eval("URL.createObjectURL = b => {window.taBlob = b; return 'blob:mock'}; "
              "HTMLAnchorElement.prototype.click = () => {}; document.querySelector('.ta-export').click()")
    text = page.eval('window.taBlob.text()')
    assert 'private-text' not in text and d.name not in text and 'processes' not in text
    data = json.loads(text)
    assert data['dispatch']['undispatched'] == 1 and data['quality']['journal'] == 2
    assert data['recovery']['followed_by_ok'] == data['behaviors'][0]['retry_ok'] == 1
    page.eval("document.querySelector('.ta-history').click()")
    page.wait_for("document.querySelector('.ta-quality')?.innerText.includes('未读取会话日志')")
    assert not page.eval("document.querySelector('.ta-body').innerText.includes('文件读取')")
