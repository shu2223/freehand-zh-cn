"""A report must distinguish waiting from writes, and a response from the multiple calls it emitted."""
from __future__ import annotations

import json
import re
import time

import pytest

from fakes import FakeResponses, call, say
from test_server import Client
from freehand import session, toolstats
from freehand.runtime import agent, calltrace, exec_sessions


def log(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row) + '\n')


def event(turn, action, **fields):
    return dict(dict(ts=time.time(), turn=turn, request=turn, index=1, batch_size=1, action=action,
                     status='running', model='test-model', duration_ms=20, model_output_tokens=17, model_ms=30,
                     terminal='1:1', output_chars=0, yield_time_ms=500), **fields)


@pytest.mark.parametrize('command,label', [
    ('/usr/bin/python3.11 -i', 'python'), ('uv run --no-sync python -', 'python'), ('sqlite3 db', 'sqlite3'),
    ('node.exe', 'node'), ('echo python', 'other'), ('some-private-program --flag', 'other'), (None, 'other')])
def test_program_labels_are_fixed(command, label):
    assert calltrace.program_family(command) == label


def test_loop_captures_writes_costs_and_unpolled_terminal_exit(tmp_path, monkeypatch):
    def no_pty(*args):
        raise OSError()

    def next_calls(body):
        latest = [x['output'] for x in body['input'] if x.get('type') == 'function_call_output'][-1]
        key = re.search(r'session_id=(\w+)', latest)[1]
        return [call('interact', i, session_id=key, input=text, yield_time_ms=0)
                for i, text in enumerate(['', '', 'sample-a\n', 'sample-b\n', '\x03'], 2)]

    monkeypatch.setattr(exec_sessions, '_pty', no_pty)
    server = FakeResponses([[call('bash', 1, command="bash -c 'read x; read y; sleep 30'", interactive=True,
                                  yield_time_ms=0)], next_calls, [say('ok')]])
    try:
        d = session.create(tmp_path, interactive=True, overrides={'api_base': server.url, 'persistent_exec': True})
        a = agent.Agent(d)
        a.start()
        assert a.submit('go') == ('replied', 'ok')
        a.close_exec()
    finally:
        server.close()
    report = toolstats.analyze(7)
    total = report['total']
    assert total['calls'] == 6 and total['output_tokens'] == 100 and total['responses'] == 2
    assert total['empty'] == 2 and not total.get('empty_tokens')
    assert total['multi_input'] == 1 and total['interrupts'] == 1
    (proc,) = report['processes']
    assert proc['program'] == 'bash' and proc['inputs'] == proc['longest'] == 2
    assert proc['output_tokens'] == 100 and not proc['empty_tokens']
    assert proc['status'] == 'cancelled' and proc['lifetime_ms'] >= 0
    assert report['families'][0]['output_tokens'] == 100
    assert report['families'][0]['command_chars'] == len("bash -c 'read x; read y; sleep 30'")
    assert 'sample-' not in json.dumps(report)
    assert 'sample-' not in (a.trace.dir / 'tools.jsonl').read_text(encoding='utf-8')
    assert len(server.requests) == 3
    assert toolstats.analyze(7, history=True)['total'] == total


def test_join_scoped_to_session_whole_batches_only_and_program_restarts(tmp_path):
    for i in range(2):
        d = session.create(tmp_path, interactive=True)
        trace = calltrace.trace_dir(d)
        log(trace / 'tools.jsonl', event(1, 'launch', program='python'),
            event(2, 'poll', batch_size=2), event(2, 'poll', batch_size=2, index=2),
            event(3, 'input', sent=False), event(4, 'input', sent=True),
            event(5, 'poll', batch_size=2), event(6, 'poll', status='ok'))
        if i:
            log(trace / 'tools.jsonl', event(7, 'bash', status='ok', terminal=None, program='python'))
            log(trace / 'terminal-exits.jsonl', dict(terminal='1:1', status='timeout', lifetime_ms=730))
    report = toolstats.analyze(7)
    t = report['total']
    assert t['sessions'] == 2 and t['calls'] == 15 and t['responses'] == 13 and t['output_tokens'] == 221
    assert t['empty'] == 6 and t['empty_responses'] == 2 and t['empty_tokens'] == 34 and t['model_ms'] == 390
    assert t['timeouts'] == 1 and t['multi_input'] == 0
    assert report['waits'] == [{'ms': 500, 'polls': 8, 'empty': 6}]
    polls = next(b for b in report['behaviors'] if b['behavior'] == 'poll')
    assert polls['sessions'] == 2 and polls['peak_session_calls'] == 4
    assert {p['status'] for p in report['processes']} == {'ok', 'timeout'}
    assert report['families'][0]['repeat_starts'] == 1
    assert report['families'][0]['empty_tokens'] == 34
    assert toolstats.analyze(7, sid=d.name)['total']['calls'] == 8


def test_history_is_opt_in_deidentified_and_deduplicated(tmp_path):
    d = session.create(tmp_path, interactive=True, overrides={'persistent_exec': True})
    trace = calltrace.trace_dir(d)
    now = time.time()
    log(trace / 'requests.jsonl', dict(kind='request', ts=now - 2))
    old = dict(kind='model_call', ts=now, output_tokens=41, latency_s=.8, request_model='test-model')
    launch = dict(kind='tool_call', ts=now, turn=1, tool='bash',
                  args=json.dumps(dict(command='python -i private-script', interactive=True)))
    log(d / 'log' / 'journal.jsonl', dict(old, ts=now - 30), dict(launch, ts=now - 30), dict(old, request=1), launch,
        dict(kind='tool_result', ts=now, terminal_status='[session_id=abcde1234567, 0.1s]', exit_code=None),
        dict(old, request=2), dict(kind='tool_call', ts=now, turn=2, tool='interact',
                                   args=json.dumps(dict(session_id='abcde1234567', input='\x03'))),
        dict(kind='tool_result', ts=now, exit_code=130, terminal_status='[exit 130, 0.2s]'))
    assert not toolstats.analyze(7)['total'].get('calls')
    log(trace / 'tools.jsonl', dict(ts=now, turn=1, index=1, action='launch', status='running',
                                   duration_ms=30, terminal='1:1', batch_size=1, model='test-model'))
    path = trace / 'tools.jsonl'
    before = path.read_bytes()
    r = toolstats.analyze(7, history=True)
    assert r['total']['calls'] == 2 and r['total']['output_tokens'] == 82 and r['total']['historical'] == 1
    assert r['processes'][0]['program'] == 'python' and r['total']['interrupts'] == 1
    assert 'abcde1234567' not in json.dumps(r) and 'private-script' not in json.dumps(r)
    assert path.read_bytes() == before
    (d / 'config.json').write_text('{"persistent_exec": true, "tool_metrics": false}', encoding='utf-8')
    assert toolstats.analyze(7, history=True)['total']['calls'] == 1


def test_authenticated_aggregate_only_and_period_filter(tmp_path):
    client = Client(tmp_path)
    try:
        d = session.create(tmp_path, interactive=True)
        trace = calltrace.trace_dir(d)
        log(trace / 'tools.jsonl', event(1, 'launch', program='private-text', command='private-text',
                                        terminal='private-text', model='private-text/\r', ts=time.time() - 2 * 86400))
        url = '/api/tool-stats'
        assert client.request(url, token=False)[0] == 403
        assert client.request(url + '?days=-1')[0] == 400
        assert client.request(url + '?history=maybe')[0] == 400
        assert not client.request(url + '?days=1')[1]['total'].get('calls')
        status, report = client.request(url)
        assert status == 200 and report['total']['calls'] == 1 and report['families'][0]['program'] == 'other'
        assert 'private-text' not in json.dumps(report) and d.name not in json.dumps(report)
    finally:
        client.close()


def test_plain_invocations_of_distinct_programs_share_one_response_but_not_its_cost(tmp_path):
    d = session.create(tmp_path, interactive=True)
    trace = calltrace.trace_dir(d)
    log(trace / 'tools.jsonl', event(1, 'bash', program='python', terminal=None, status='ok', batch_size=2),
        event(1, 'bash', program='node', terminal=None, status='ok', batch_size=2, index=2))
    report = toolstats.analyze(7)
    assert report['total']['output_tokens'] == 17
    assert all('output_tokens' not in f for f in report['families'])
    assert report['total']['interrupts'] == report['total']['timeouts'] == 0
    assert report['total']['multi_input'] == report['total']['persistent'] == 0


def test_unpolled_timeout_and_no_exit_measurement_when_metrics_disabled(tmp_path):
    d = session.create(tmp_path, interactive=True)
    a = agent.Agent(d)
    a.cfg.update(workdir=str(tmp_path), persistent_exec=True)
    args = dict(command='sleep 30', timeout_s=1, interactive=True, yield_time_ms=0)
    try:
        a.tool_bash(args, 1)
        proc = next(iter(a._sessions.live.values()))
        assert proc.done.wait(5)
        a.cfg['tool_metrics'] = False
        a.tool_bash(args, 2)
    finally:
        a.close_exec()
    (exit_event,) = (a.trace.dir / 'terminal-exits.jsonl').read_text(encoding='utf-8').splitlines()
    assert json.loads(exit_event)['status'] == 'timeout'
    assert json.loads(exit_event)['lifetime_ms'] >= 900


def test_multi_process_response_is_not_charged_to_each_terminal(tmp_path):
    d = session.create(tmp_path, interactive=True)
    trace = calltrace.trace_dir(d)
    log(trace / 'tools.jsonl', event(1, 'launch', program='node', batch_size=2),
        event(1, 'launch', program='node', batch_size=2, index=2, terminal='1:2'),
        event(2, 'poll', terminal='1:2'))
    report = toolstats.analyze(7)
    assert report['families'][0]['output_tokens'] == 34
    first, second = sorted(report['processes'], key=lambda r: r['index'])
    assert 'output_tokens' not in first
    assert second['output_tokens'] == second['empty_tokens'] == 17


@pytest.mark.parametrize('command,category', [
    ('cat private-file | grep pytest', 'read'), ('sed -i s/old/new/ file', 'edit'), ('rg private', 'search'),
    ('uv run --no-sync python -m pytest -q', 'test'), ('npm run build', 'build'), ('git diff', 'status'),
    ('powershell.exe -NoProfile -NonInteractive -Command "[Console]::OutputEncoding = [Text.Encoding]::UTF8; '
     '$items=Get-ChildItem ."', 'search'), ('pwsh -NoProfile -Command "Get-Process"', 'diagnose'),
    ('python -m pip install private-package', 'dependencies'), ('pwd && echo data', 'environment'),
    ('echo "cat private-file"', 'other'), ('private-program', 'other'), (None, 'other')])
def test_behavior_uses_fixed_leading_operations(command, category):
    assert calltrace.command_behavior(command) == category


def test_native_patterns_scope_retries_to_one_submission_and_never_copy_commands(tmp_path, monkeypatch):
    def command(i):
        return call('bash', i, command='cat private-sample')

    server = FakeResponses([[command(1), command(2)], [command(3)], [command(4)], [say('ok')],
                            [command(5)], [say('done')]])
    results = iter([1, 1, 1, 0, 0])

    def execute(args, k):
        code = next(results)
        return agent._ToolResult('constant', 'nonzero' if code else 'ok', exit_code=code, output_chars=0)

    try:
        d = session.create(tmp_path, interactive=True, overrides={'api_base': server.url, 'tool_metrics': True})
        a = agent.Agent(d)
        a.start()
        monkeypatch.setattr(a, 'tool_bash', execute)
        assert a.submit('first') == ('replied', 'ok')
        assert a.submit('second') == ('replied', 'done')
    finally:
        server.close()
    trace = calltrace.trace_dir(d)
    for file in ('tools.jsonl', 'tool-batches.jsonl'):
        assert 'private-sample' not in (trace / file).read_text(encoding='utf-8')
    rows = [json.loads(line) for line in (trace / 'tools.jsonl').read_text(encoding='utf-8').splitlines()]
    assert [r.get('previous') for r in rows] == [None, '1:1', '1:2', '2:1', None]
    assert [r['task'] for r in rows] == [1, 1, 1, 1, 5]
    report = toolstats.analyze(7)
    assert 'journal' not in report['quality'] and 'private-sample' not in json.dumps(report)
    group, = report['behaviors']
    assert group['behavior'] == 'read' and group['calls'] == group['no_output'] == 5
    assert group['repeats'] == 3 and group['retries'] == 2 and group['retry_ok'] == group['same_failure'] == 1
    assert group['output_tokens'] == 200
    chain = report['recovery']
    assert chain['longest_streak'] == 2 and chain['chains'] == chain['followed_by_ok'] == 1
    assert chain['output_tokens'] == 100 and chain['measured'] == 1
    assert report['dispatch'] == dict(batches=4, proposed=5, dispatched=5, written=5, undispatched=0, write_failures=0)
    checked = toolstats.analyze(7, history=True)
    assert checked['quality']['journal'] == checked['quality']['matched'] == 5
    assert checked['behaviors'] == report['behaviors']


def test_partial_dispatch_and_missing_write_are_visible_even_with_no_metrics(tmp_path, monkeypatch):
    server = FakeResponses([[call('bash', i, command='private-text') for i in (1, 2, 3)],
                            [call('bash', 4, command='true')], [say('done')]])
    try:
        d = session.create(tmp_path, interactive=True, overrides={'api_base': server.url, 'tool_metrics': True})
        a = agent.Agent(d)
        a.start()

        def stop(*args):
            raise agent.Cancelled()

        with monkeypatch.context() as patch:
            patch.setattr(a, 'tool_bash', stop)
            with pytest.raises(agent.Cancelled):
                a.submit('stop')
        report = toolstats.analyze(7)
        assert report['dispatch']['undispatched'] == 2 and report['dispatch']['dispatched'] == 1
        assert report['total']['calls'] == report['total']['incomplete_batches'] == 1
        assert report['actions'][0]['outcomes'] == {'cancelled': 1}
        path = a.trace.dir / 'tools.jsonl'
        path.unlink()
        path.mkdir()
        assert a.submit('go') == ('replied', 'done')
    finally:
        server.close()
    report = toolstats.analyze(7)
    assert not report['total']['calls'] and report['quality']['read_errors'] == 1
    assert report['dispatch'] == dict(batches=2, proposed=4, dispatched=2, written=1, undispatched=2, write_failures=1)
    assert 'private-text' not in json.dumps(report)
    assert toolstats.analyze(7, True)['total']['historical'] == 2


def test_quality_counts_bad_rows_and_distinguishes_mixed_batches(tmp_path):
    d = session.create(tmp_path, interactive=True)
    trace = calltrace.trace_dir(d)
    old = time.time() - 3 * 86400
    first = event(1, 'bash', task=1, behavior='read', status='ok', batch_size=2)
    log(trace / 'tools.jsonl', first, first, event(1, 'bash', task=1, index=2, batch_size=2, behavior='search'),
        event(2, 'bash', behavior='private-text', status='private_status', duration_ms=0),
        event(3, 'bash', ts=old), event(4, 'bash', duration_ms=-1), None)
    with (trace / 'tools.jsonl').open('a', encoding='utf-8') as f:
        f.write('{"cut":')
    batch = dict(ts=time.time(), turn=1, proposed=2, dispatched=2, written=2)
    log(trace / 'tool-batches.jsonl', batch, batch, dict(batch, ts=old, turn=2), dict(batch, written=4))
    report = toolstats.analyze(1)
    q = report['quality']
    assert q['native'] == report['total']['calls'] == 3 and q['duplicates'] == q['duplicate_batches'] == 1
    assert q['invalid_rows'] == 4 and q['missing_behavior'] == q['unobserved'] == 1
    assert report['dispatch']['proposed'] == 2 and report['total']['output_tokens'] == 34
    assert q['mixed_behavior_tokens'] == 17 and 'private' not in json.dumps(report)
    assert sum(b.get('output_tokens', 0) for b in report['behaviors']) == 17


def test_partial_history_does_not_invent_delivery_empty_polls_or_timings(tmp_path):
    d = session.create(tmp_path, interactive=True, overrides={'tool_metrics': True})
    trace = calltrace.trace_dir(d)
    now = time.time()
    log(trace / 'requests.jsonl', dict(kind='request', ts=now - 1))
    for turn, args in enumerate([dict(command='cat private-file', interactive=True), dict(input='private-input'),
                                 dict(input='private-input'), {}], 1):
        if turn != 1:
            args['session_id'] = 'abcde1234567'
        log(d / 'log' / 'journal.jsonl', dict(ts=now, kind='model_call', request=turn, request_model='test'),
            dict(ts=now, kind='tool_call', turn=turn, tool='bash' if turn == 1 else 'interact', args=json.dumps(args)),
            dict(ts=now, kind='tool_result', terminal_status='[session_id=abcde1234567, 0.1s]'))
    log(trace / 'tools.jsonl', event(1, 'launch', program='other', model_output_tokens=None))
    before = toolstats.analyze(7)
    assert before['quality']['native'] == before['quality']['missing_behavior'] == 1
    assert before['dispatch'] is None and 'journal' not in before['quality']
    report = toolstats.analyze(7, True)
    q, t = report['quality'], report['total']
    assert q['native'] == q['matched'] == 1 and q['journal'] == 4 and t['historical'] == 3
    assert t['multi_input'] == t['empty'] == 0 and t['possible_multi_input'] == 1
    assert q['missing_duration'] == 3 and q['unknown_delivery'] == report['processes'][0]['uncertain_inputs'] == 2
    assert next(r for r in report['actions'] if r['action'] == 'input')['p50_ms'] is None
    assert 'private' not in json.dumps(report)


def test_chains_break_on_gaps_partial_data_and_task_boundaries(tmp_path):
    d = session.create(tmp_path, interactive=True)
    start = time.time() - 100

    def row(turn, status, task=1, **fields):
        return event(turn, 'bash', status=status, task=task, ts=start + turn, **fields)

    log(calltrace.trace_dir(d) / 'tools.jsonl', row(1, 'error'), row(2, 'ok', task=2, previous='1:1'),
        row(3, 'timeout', task=2), row(5, 'ok', task=2), row(6, 'nonzero', task=6),
        row(7, 'ok', task=6, batch_size=2), row(8, 'ok', task=6), row(9, 'invalid', task=9),
        row(10, 'running', task=9, model_output_tokens=None), row(11, 'ok', task=9),
        event(12, 'interrupt', status='nonzero', task=9, ts=start + 12))
    result = toolstats.analyze(7)
    r = result['recovery']
    assert r['chains'] == 4 and r['nonzero_only'] == r['followed_by_ok'] == 1
    assert r['elapsed_ms'] == 2000 and not r['measured'] and 'output_tokens' not in r
    assert all(not b.get('retries') for b in result['behaviors'])
