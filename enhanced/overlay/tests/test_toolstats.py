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
