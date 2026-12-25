"""Local-only tool measurements, across complete, invalid and interrupted model calls."""
from __future__ import annotations

import json
import re
import time

import pytest

from fakes import FakeResponses, call, make_session, say
from freehand import cli, session
from freehand.runtime import agent, calltrace, exec_sessions


def metrics(d):
    return calltrace.trace_dir(d) / "tools.jsonl"


def records(d):
    return [json.loads(line) for line in metrics(d).read_text(encoding="utf-8").splitlines()]


def test_metrics_follow_each_attempt_without_copying_model_or_shell_text(tmp_path):
    server = FakeResponses([[
        call("bash", 1, command="echo sample-output; exit 17", description="sample-description"),
        call("bash", 2, command="sample-blocked"),
        call("interact", 3, session_id="sample-id", input="sample-input"),
        call("sample-tool", 4),
        {**call("bash", 5), "arguments": "{"},
        call("bash", 6, command="sample-exception"),
        call("bash", 7, command="true", interactive=True, yield_time_ms=-1),
    ], [say("sample-reply")]])

    def hook(cmd):
        if cmd == "sample-exception":
            raise ValueError("sample-failure")
        if cmd == "sample-blocked":
            return "sample-reason"

    try:
        h = make_session(tmp_path, server.url, persistent_exec=True, tool_output_max_chars=3)
        a = agent.Agent(h)
        a.pre_bash_hook = hook
        a.start()
        assert a.submit("sample-question") == ("replied", "sample-reply")
        assert "sample-failure" in json.dumps(server.requests[-1])
        assert "duration_ms" not in json.dumps(server.requests)
    finally:
        server.close()
    assert "sample-" not in metrics(h).read_text(encoding="utf-8")
    rows = records(h)
    assert [r["status"] for r in rows] == ["nonzero", "blocked", "unknown_session", "unknown_tool", "invalid",
                                           "error", "invalid"]
    assert [r["index"] for r in rows] == list(range(1, 8))
    assert all(r["turn"] == r["request"] == 1 and r["duration_ms"] >= 0 and r["batch_size"] == 7 for r in rows)
    assert rows[0]["exit_code"] == 17 and rows[0]["truncated"] and rows[0]["output_chars"] > 3
    assert rows[0]["command_chars"] == len("echo sample-output; exit 17") and rows[0]["has_description"]
    assert rows[2]["action"] == "input" and rows[3]["tool"] == "unknown"
    assert calltrace.Reader(calltrace.trace_dir(h)).check(2)


def test_interactive_metrics_link_calls_and_count_only_empty_running_polls(tmp_path, monkeypatch, capsys):
    def no_pty(*args):
        raise OSError("no terminal")

    monkeypatch.setattr(exec_sessions, "_pty", no_pty)
    monkeypatch.setattr(exec_sessions, "SPOOL_LIMIT", 150000)
    terminals = []

    def follow(body):
        last = [x["output"] for x in body["input"] if x.get("type") == "function_call_output"][-1]
        key = re.search(r"session_id=(\w+)", last)[1]
        terminals.append(key)
        return [call("interact", 2, session_id=key, yield_time_ms=0),
                call("interact", 3, session_id=key, input="example-line\n", yield_time_ms=5000)]

    command = "read line; printf '%0300000d' 1; echo $line"
    server = FakeResponses([[call("bash", 1, command=command, interactive=True, yield_time_ms=0)], follow, [say("ok")]])
    try:
        d = session.create(tmp_path, interactive=True, overrides={"api_base": server.url, "persistent_exec": True})
        a = agent.Agent(d)
        a.start()
        assert a.submit("run") == ("replied", "ok")
    finally:
        server.close()
    launch, poll, send = records(d)
    assert launch["terminal"] == poll["terminal"] == send["terminal"] == "1:1"
    assert not launch["tty"] and launch["status"] == poll["status"] == "running"
    assert poll["output_chars"] == 0 and poll["yield_time_ms"] == 0
    assert send["input_chars"] == len("example-line\n") and send["exit_code"] == 0 and send["status"] == "ok"
    assert send["dropped_bytes"] > 0 and send["truncated"]
    text = metrics(d).read_text(encoding="utf-8")
    assert terminals[0] not in text and "example-line" not in text and "printf" not in text
    assert cli.main(["stats", "--tools", "--by-model", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["calls"] == 3
    groups = {r["action"]: r for r in report["rows"]}
    assert groups["poll"]["empty_polls"] == groups["launch"]["pipe_launches"] == groups["input"]["truncated"] == 1
    assert groups["poll"]["model"] == a.cfg["model"]
    assert cli.main(["sessions", "rm", d.name, "-y"]) == 0
    assert not metrics(d).exists()


@pytest.mark.parametrize("options", [{}, {"persistent_exec": True, "tool_metrics": False}])
def test_no_metrics_in_original_mode_or_after_opt_out(tmp_path, options):
    server = FakeResponses([[call("bash", 1)], [say("ok")]])
    try:
        h = make_session(tmp_path, server.url, **options)
        assert agent.Agent(h).run() == 0
        assert not metrics(h).exists()
        assert not (calltrace.trace_dir(h) / "tool-batches.jsonl").exists()
    finally:
        server.close()


def test_metrics_opt_in_resume_cancel_and_unwritable_file(tmp_path, monkeypatch):
    server = FakeResponses([[call("bash", 1)], [say("ok")], [call("bash", 2, command="true")],
                            [call("bash", 3)], [say("done")]])
    try:
        session.save_setting("tool_metrics", True)
        d = session.create(tmp_path, interactive=True, overrides={"api_base": server.url})
        a = agent.Agent(d)
        a.start()
        assert a.submit("first") == ("replied", "ok")
        resumed = agent.Agent(d)
        resumed.start()

        def cancel(*args):
            raise agent.Cancelled()

        monkeypatch.setattr(resumed, "tool_bash", cancel)
        with pytest.raises(agent.Cancelled):
            resumed.submit("second")
        assert [r["status"] for r in records(d)] == ["invalid", "cancelled"]
        metrics(d).unlink()
        metrics(d).mkdir()
        assert resumed.submit("third") == ("replied", "done")
    finally:
        server.close()


def test_tool_stats_filter_per_call_and_skip_partial_rows_and_orphans(tmp_path, capsys):
    now = time.time()
    for i in range(2):
        d = session.create(tmp_path, interactive=True)
        metrics(d).parent.mkdir(parents=True)
        with metrics(d).open("w", encoding="utf-8") as f:
            for elapsed, ms in [(7200, 12 + i), (2 * 86400, 9999)]:
                row = dict(ts=now - elapsed, duration_ms=ms, status="ok", action="bash", model=f"example-{i}")
                f.write(json.dumps(row) + "\n")
            f.write('null\n{}\n{"ts":')
    assert cli.main(["stats", "--tools", "--days", "1", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    (row,) = result["rows"]
    assert result["calls"] == 2 and row["p50_ms"] == 12 and row["p95_ms"] == 13
    assert row["outcomes"] == {"ok": 2}
    d.rename(tmp_path / "trashed")
    assert cli.main(["stats", "--tools", "--days", "1"]) == 0
    out = capsys.readouterr().out
    assert "ok=1" in out and "p95 ms" in out


def test_close_timeout_and_session_limit_are_separate_outcomes(tmp_path):
    def close(body):
        launched = next(x["output"] for x in body["input"] if x.get("type") == "function_call_output")
        key = re.search(r"session_id=(\w+)", launched)[1]
        return [call("interact", 3, session_id=key, close=True),
                call("bash", 4, command="sleep 20", interactive=True, timeout_s=1, yield_time_ms=5000)]

    server = FakeResponses([[call("bash", 1, command="sleep 20", interactive=True, yield_time_ms=0),
                             call("bash", 2, command="true", interactive=True)], close, [say("ok")]])
    try:
        h = make_session(tmp_path, server.url, persistent_exec=True, persistent_exec_max_sessions=1)
        assert agent.Agent(h).run() == 0
        rows = records(h)
        assert [r["status"] for r in rows] == ["running", "session_limit", "closed", "timeout"]
        assert rows[2]["action"] == "close" and rows[3]["timeout_s"] == 1
    finally:
        server.close()
