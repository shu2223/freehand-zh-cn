"""The desktop shell and web share a settings page; check its controls in real Chromium."""
from __future__ import annotations

import json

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
