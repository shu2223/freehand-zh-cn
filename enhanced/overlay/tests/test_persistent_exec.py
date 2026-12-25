"""Real processes, scripted model. No provider or credentials needed."""
from __future__ import annotations

import concurrent.futures
import re
import shutil
import time

import pytest

from fakes import FakeResponses, call, make_session, say, transcript
from freehand import control, session, ui
from freehand.runtime import agent, exec_sessions, providers


@pytest.fixture
def a(tmp_path):
    instance = agent.Agent(tmp_path)
    instance.cfg.update(workdir=str(tmp_path), persistent_exec=True)
    try:
        yield instance
    finally:
        instance.close_exec()


def sid(output):
    m = re.search(r"session_id=(\w+)", output)
    assert m, output
    return m[1]


def start(a, command, **options):
    args = dict(command=command, interactive=True, yield_time_ms=0)
    return sid(a.tool_bash({**args, **options}, 1))


def interact(a, key, text="", ms=500, **options):
    return a.tool_interact(dict(session_id=key, input=text, yield_time_ms=ms, **options), 2)


def test_opt_in_only(a, tmp_path, isolated_home):
    original = agent.Agent(tmp_path / "original")
    assert original.tools == agent.tool_specs(original.user)
    assert [t["name"] for t in original.tools] == ["bash"]
    assert "unknown tool" in interact(original, "x")
    assert "enabled" in original.tool_bash(dict(command="touch bad", interactive=True), 1)
    assert not (tmp_path / "bad").exists()
    assert "[exit 0" in a.tool_bash(dict(command="echo normal"), 1)
    assert a._sessions is None
    assert "yield_time_ms" in a.tool_bash(dict(command="touch bad", interactive=True, yield_time_ms=-1), 1)
    assert "expected" in interact(a, "x", "echo x", close=True)
    session.save_setting("persistent_exec", True)
    assert session.new_config(tmp_path, interactive=True)["persistent_exec"] is True
    for provider in (providers.Chat(), providers.Anthropic()):
        tools = provider.tools(a.tools)
        assert [t.get("function", t)["name"] for t in tools] == ["bash", "interact"]


def test_real_terminal_shell_state_isolated_and_gated(a, tmp_path, monkeypatch):
    monkeypatch.setenv("FH_FAKE_SECRET", "must-not-leak")
    a.cfg.update(persistent_exec_max_sessions=2, shell_environment_policy={"ignore_default_excludes": False})
    checks, done = [], []
    a.pre_bash_hook = lambda text: checks.append(text) or ("denied" if "forbidden" in text else None)
    a.post_bash_hook = lambda *args: done.append(args)
    assert "denied" in a.tool_bash(dict(command="forbidden", interactive=True), 1)
    keys = [start(a, "bash --noprofile --norc -i") for _ in range(2)]
    assert keys[0] != keys[1]
    assert all(a._sessions.live[k].tty for k in keys)
    assert "limit" in a.tool_bash(dict(command="echo x", interactive=True), 3)
    other = agent.Agent(tmp_path / "other")
    other.cfg["persistent_exec"] = True
    assert "unknown" in interact(other, keys[0])
    assert "denied" in interact(a, keys[0], "forbidden\n")
    for i, k in enumerate(keys):
        interact(a, k, f"v={i + 6}; f() {{ echo $((v*11)); }}\n", 150)
    for i, k in enumerate(keys):
        text = interact(a, k, 'f; echo "${FH_FAKE_SECRET:-filtered}"; exit 0\n', 5000)
        assert str((i + 6) * 11) in text and "must-not-leak" not in text and "[exit 0" in text
    assert not a._sessions.live and len(checks) == 9
    assert [row[1] for row in done] == [0, 0]


@pytest.mark.parametrize("program,assign,query,leave", [
    ("python", "d = {'x': 6}", "print(d['x'] * 7)", "exit()"),
    ("node", "let d = {x:6}", "console.log(d.x * 7)", ".exit"),
])
def test_repl_state(a, program, assign, query, leave):
    if not shutil.which(program):
        pytest.skip(program)
    key = start(a, program + " -i")
    assert sid(interact(a, key, assign + "\n", 700)) == key
    output = interact(a, key, query + "\n", 800)
    end = interact(a, key, leave + "\n", 5000)
    assert "42" in output + end and "[exit 0" in end


def test_incremental_polls_and_exit(a):
    key = start(a, "echo first; read -r x; echo second >&2; exit 17")
    first = interact(a, key, ms=1000)
    assert "first" in first and sid(first) == key
    assert "first" not in interact(a, key, ms=0)
    last = interact(a, key, "ok\n", 5000)
    assert "first" not in last and "second" in last and "[exit 17" in last
    assert "unknown" in interact(a, key)


def test_timeout_without_poll_close_and_tree_cleanup(a, tmp_path):
    key = start(a, "sleep 20", timeout_s=1)
    p = a._sessions.live[key]
    assert p.done.wait(5)
    assert "1s timeout" in interact(a, key, ms=0)
    key = start(a, "(sleep 1; touch orphan) & echo ready; wait")
    assert "ready" in interact(a, key, ms=700)
    assert "closed" in interact(a, key, close=True)
    time.sleep(1.1)
    assert not (tmp_path / "orphan").exists() and not a._sessions.live


def test_parallel_wait_and_cancel(a):
    keys = [start(a, "sleep 60") for _ in range(2)]
    processes = list(a._sessions.live.values())
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        waits = [pool.submit(interact, a, k, "", 30000) for k in keys]
        for _ in range(100):
            if all(p.busy.locked() for p in processes):
                break
            time.sleep(.01)
        assert "busy" in interact(a, keys[0])
        a.cancel()
        for future in waits:
            with pytest.raises(agent.Cancelled):
                future.result(timeout=4)
    assert all(p.done.is_set() and not p.reader.is_alive() for p in processes)
    assert not a._sessions.live


def no_pty(*args):
    raise OSError("no terminal")


def test_pipe_fallback_and_spool_bound(a, monkeypatch):
    monkeypatch.setattr(exec_sessions, "_pty", no_pty)
    monkeypatch.setattr(exec_sessions, "SPOOL_LIMIT", 150000)
    a.cfg["tool_output_max_chars"] = 120
    first = a.tool_bash(dict(command="read x; echo $x; printf '%0300000d' 1; echo tail", interactive=True,
                             yield_time_ms=0), 1)
    assert "no PTY" in first
    result = interact(a, sid(first), "answer\n", 5000)
    assert "answer" in result and "tail" in result and "full output:" in result and len(result) < 600
    saved = a.out_path(2).read_bytes()
    assert b"bytes discarded" in saved and 130000 < len(saved) < 170000


def test_agent_loop_across_submits_and_replay(tmp_path):
    def follow(body):
        last = [x["output"] for x in body["input"] if x.get("type") == "function_call_output"][-1]
        return [call("interact", 2, session_id=sid(last), input="21\n", yield_time_ms=5000)]

    server = FakeResponses([[call("bash", 1, command="read n; echo $((n*2))", interactive=True, yield_time_ms=0)],
                            [say("waiting")], follow, [say("finished")]])
    try:
        h = make_session(tmp_path, server.url + "/v1", persistent_exec=True)
        a = agent.Agent(h)
        a.start()
        assert a.submit("begin") == ("replied", "waiting")
        assert a.submit("continue") == ("replied", "finished")
        assert len(server.requests) == 4 and a.meta["tool_calls"] == 2
        assert [t["name"] for t in server.requests[0]["tools"]] == ["bash", "interact"]
        assert "Tools: bash, interact." in server.requests[0]["instructions"]
        results = [x["output"] for x in transcript(h) if x.get("type") == "function_call_output"]
        assert ui.bash_parts(results[0])[1] and "42" in results[1] and "[exit 0" in results[1]
        entries = [e for e in control.history(h) if e["type"] == "tool"]
        assert all(e["ok"] for e in entries) and [e["name"] for e in entries] == ["bash", "interact"]
        assert not a._sessions.live
    finally:
        server.close()


def test_web_interrupt_releases_terminal(tmp_path):
    from repl_driver import wait_until
    from test_server import Client

    client = Client(tmp_path / "work")
    server = FakeResponses([[call("bash", 1, command="sleep 60", interactive=True, yield_time_ms=30000)]])
    try:
        session.save_setting("api_base", server.url)
        session.save_setting("persistent_exec", True)
        session.set_trust(client.hub.cwd, True)
        key = client.request("/api/sessions", {})[1]["id"]
        path = f"/api/sessions/{key}"
        ctl = client.hub.controller(key)
        assert client.request(path + "/message", {"text": "wait"})[0] == 200
        wait_until(lambda: ctl.agent._sessions and ctl.agent._sessions.live, what="a live terminal")
        p = next(iter(ctl.agent._sessions.live.values()))
        assert client.request(path + "/interrupt", {}) == (200, {"ok": True})
        wait_until(lambda: not ctl.busy, what="user stop")
        assert p.done.is_set() and not ctl.agent._sessions.live
        assert len(server.requests) == 1 and not ctl.agent.provider.open_calls(ctl.agent.items)
    finally:
        server.close()
        client.close()


def test_headless_exit_closes_unfinished_jobs(tmp_path):
    server = FakeResponses([[call("bash", 1, command="sleep 60", interactive=True, yield_time_ms=0)], [say("ok")]])
    try:
        h = make_session(tmp_path, server.url, persistent_exec=True)
        a = agent.Agent(h)
        assert a.run() == 0 and not a._sessions.live
        assert "description" not in server.requests[0]["tools"][0]["parameters"]["properties"]
        assert sid(next(x["output"] for x in transcript(h) if x.get("type") == "function_call_output"))
    finally:
        server.close()
