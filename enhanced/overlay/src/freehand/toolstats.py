"""Local, read-only tool analysis. Never return a journal row, command, path or terminal handle to the browser."""
from __future__ import annotations

import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterator

from freehand import session, stats
from freehand.runtime import calltrace
from freehand.runtime.agent import base_model

Row = dict[str, Any]
EXITS = ("ok", "nonzero", "timeout", "closed", "cancelled", "error")


def _number(value: Any) -> int:
    return value if type(value) is int and 0 <= value < 2**53 else 0


def _ms(seconds: Any) -> int:
    return round(seconds * 1000) if type(seconds) in (float, int) and 0 <= seconds < 1e10 else 0


def _historical(d: Path, since: float) -> Iterator[Row]:
    """Opt-in compatibility for older enhanced sessions. Only pair calls and results within one model response."""
    config, journal = d / "config.json", d / "log" / "journal.jsonl"
    if any(p.is_symlink() for p in (d, config, d / "log", journal)):
        return
    try:
        cfg = json.loads(config.read_bytes())
    except (OSError, ValueError, RecursionError):
        return
    if not isinstance(cfg, dict) or cfg.get("tool_metrics", cfg.get("persistent_exec")) is not True:
        return
    # Branches copy the journal but not the request trace. Exclude their inherited prefix.
    requests = calltrace.trace_dir(d) / "requests.jsonl"
    if requests.is_symlink():
        return
    first = next((r.get("ts") for r in stats._lines(requests)
                  if isinstance(r, dict) and r.get("kind") == "request"), None)
    if type(first) not in (int, float):
        return
    terminals: dict[str, str] = {}
    batch: list[Row] = []
    model = None
    pending = None
    for ev in stats._lines(journal):
        if not isinstance(ev, dict) or type(ev.get("ts")) not in (int, float) or ev["ts"] < first:
            continue
        kind = ev.get("kind")
        if kind == "model_call":
            for row in batch:
                row["batch_size"] = len(batch)
                if since <= row["ts"] < 1e11:
                    yield row
            batch, model, pending = [], ev, None
        elif kind == "tool_call" and model:
            try:
                args = json.loads(ev.get("args") or "{}")
            except (TypeError, ValueError, RecursionError):
                args = {}
            args = args if isinstance(args, dict) else {}
            action = calltrace.tool_action(ev.get("tool"), args)
            turn, index = _number(ev.get("turn")), len(batch) + 1
            pending = dict(ts=ev["ts"], action=action, status="unobserved", duration_ms=0, turn=turn, index=index,
                           request=model.get("request"), model=base_model(model.get("request_model")),
                           model_output_tokens=model.get("output_tokens"), model_ms=_ms(model.get("latency_s")),
                           legacy=True)
            if action in ("bash", "launch"):
                command = args.get("command")
                pending["program"] = calltrace.program_family(command)
                pending["command_chars"] = len(command) if isinstance(command, str) else 0
            if action == "launch":
                pending["terminal"] = f"{turn}:{index}"
            elif isinstance(args.get("session_id"), str):
                pending["terminal"] = terminals.get(args["session_id"])
            if action == "poll":
                pending["yield_time_ms"] = args.get("yield_time_ms", 500)
            batch.append(pending)
        elif pending and kind in ("tool_result", "tool_error", "interrupt"):
            tail = str(ev.get("terminal_status") or "")
            live = re.match(r"\[session_id=([0-9a-f]{12})[,\]]", tail)
            if kind != "tool_result":
                status = "error" if kind == "tool_error" else "cancelled"
            elif live:
                status = "running"
                if pending["action"] == "launch":
                    terminals[live[1]] = pending["terminal"]
            elif ev.get("killed"):
                status = "timeout" if not tail or "s timeout" in tail else "closed" if "closed" in tail else "error"
            else:
                status = "ok" if ev.get("exit_code") == 0 else "nonzero"
            pending.update(ts=ev["ts"], status=status, duration_ms=_ms(ev.get("duration_s")),
                           exit_code=ev.get("exit_code"), output_chars=_number(ev.get("chars")))
            pending = None
    for row in batch:
        row["batch_size"] = len(batch)
        if since <= row["ts"] < 1e11:
            yield row


def _events(d: Path, since: float, history: bool) -> list[Row]:
    rows = list(stats.tool_events(d, since))
    if history:
        # An older metrics row can lack the program family, usage and Ctrl+C distinction. Keep its precise timings.
        keys = {(_number(r.get("turn")), _number(r.get("index"))): r for r in rows}
        for old in _historical(d, since):
            current = keys.get((old["turn"], old["index"]))
            if current is None:
                rows.append(old)
            elif "model_ms" not in current:
                current.update({k: old[k] for k in ("program", "model_ms", "model_output_tokens") if k in old})
                if old["action"] == "interrupt":
                    current["action"] = "interrupt"
    return sorted(rows, key=lambda r: (r["ts"], _number(r.get("turn")), _number(r.get("index"))))


def _exits(d: Path) -> dict[str, Row]:
    path = calltrace.trace_dir(d) / "terminal-exits.jsonl"
    if path.is_symlink():
        return {}
    return {ev["terminal"]: ev for ev in stats._lines(path) if isinstance(ev, dict)
            and isinstance(ev.get("terminal"), str) and ev.get("status") in EXITS}


def _usage(batch: list[Row], model: Counter, families: dict[str, Counter]) -> None:
    # A parallel batch is one response. A mix of polls and useful work is not a poll-only response.
    first = batch[0]
    model["responses"] += 1
    if type(first.get("model_ms")) is int:
        model["model_ms"] += _number(first["model_ms"])
    known = type(first.get("model_output_tokens")) is int
    tokens = _number(first.get("model_output_tokens"))
    model["measured"] += int(known)
    model["output_tokens"] += tokens
    if len(batch) != first.get("batch_size"):
        return
    empty_only = all(stats.empty_poll(r) for r in batch)
    if empty_only:
        model["empty_responses"] += 1
        model["empty_tokens"] += tokens
    proc = first.get("process")
    if known and proc and all(r.get("process") is proc for r in batch):
        proc["output_tokens"] = proc.get("output_tokens", 0) + tokens
        proc["empty_tokens"] = proc.get("empty_tokens", 0) + (tokens if empty_only else 0)
    programs = {r["family"] for r in batch}
    if known and len(programs) == 1 and first["family"] in families:
        family = families[first["family"]]
        family["output_tokens"] += tokens
        if empty_only:
            family["empty_tokens"] += tokens


def _processes(d: Path, events: list[Row], families: dict[str, Counter], total: Counter) -> Iterator[Row]:
    """Terminal references are only unique inside a conversation. Associate calls before attributing usage."""
    exits = _exits(d)
    terminals: dict[str, Row] = {}
    starts = Counter()
    for ev in events:
        action, status = ev["action"], ev["status"]
        turn, index = _number(ev.get("turn")), _number(ev.get("index"))
        empty = stats.empty_poll(ev)
        key = ev.get("terminal")
        key = key if isinstance(key, str) else None
        family = ev.get("program") if ev.get("program") in calltrace.PROGRAMS else "other"
        if action == "launch" and not key and f"{turn}:{index}" in exits:
            key = f"{turn}:{index}"
        started = status in ("running", "ok", "nonzero", "timeout", "closed") or key in exits
        if action in ("launch", "bash") and started:
            families[family]["starts"] += 1
            families[family]["command_chars"] += _number(ev.get("command_chars"))
            starts[family] += 1
            if action == "launch" and key:
                families[family]["persistent"] += 1
                terminals[key] = dict(program=family, session=total["sessions"], turn=turn,
                                      index=index, start=ev["ts"] - ev["duration_ms"] / 1000, status="unobserved",
                                      inputs=0, interrupts=0, polls=0, empty=0, streak=0, longest=0, output_chars=0)
        proc = terminals.get(key)
        ev["family"] = proc["program"] if proc else family if action == "bash" and started else None
        if proc:
            ev["process"] = proc
            if action in ("input", "interrupt") and ev.get("sent", True) and status in (*EXITS, "running"):
                proc["inputs" if action == "input" else "interrupts"] += 1
            proc["polls"] += int(action == "poll")
            proc["empty"] += int(empty)
            proc["streak"] = proc["streak"] + 1 if empty else 0
            proc["longest"] = max(proc["longest"], proc["streak"])
            proc["output_chars"] += _number(ev.get("output_chars"))
            if status in EXITS:
                proc["status"] = status
    for family, count in starts.items():
        if family != "other":
            families[family]["repeat_starts"] += count - 1
    for key, proc in terminals.items():
        if key in exits:
            proc.update(status=exits[key]["status"], lifetime_ms=_number(exits[key].get("lifetime_ms")))
        proc.pop("streak")
        family = families[proc["program"]]
        family["multi_input"] += int(proc["inputs"] >= 2)
        family["inputs"] += proc["inputs"]
        family["empty"] += proc["empty"]
        total["timeouts"] += int(proc["status"] == "timeout")
        total["interrupts"] += proc["interrupts"]
        yield proc


def analyze(days: int, history: bool = False, sid: str = "") -> Row:
    since = time.time() - days * 86400
    actions: dict[str, stats.ToolTotals] = defaultdict(stats.ToolTotals)
    models: dict[str, Counter] = defaultdict(Counter)
    families: dict[str, Counter] = defaultdict(Counter)
    waits: dict[int, Counter] = defaultdict(Counter)
    daily: dict[str, Counter] = defaultdict(Counter)
    total = Counter(calls=0, timeouts=0, interrupts=0)
    processes: list[Row] = []
    root = session.sessions_dir()
    for d in sorted(root.glob("*")):
        if (sid and d.name != sid) or d.is_symlink() or not d.is_dir() or calltrace.trace_dir(d).is_symlink():
            continue
        events = _events(d, since, history)
        if not events:
            continue
        total["sessions"] += 1
        processes.extend(_processes(d, events, families, total))
        batches: dict[tuple[int, int], list[Row]] = defaultdict(list)
        for ev in events:
            action = ev["action"]
            turn = _number(ev.get("turn"))
            batches[turn, _number(ev.get("request"))].append(ev)
            actions[action].add(ev)
            total["calls"] += 1
            total["historical"] += int(ev.get("legacy") is True)
            empty = stats.empty_poll(ev)
            day = daily[time.strftime("%Y-%m-%d", time.localtime(ev["ts"]))]
            day["calls"] += 1
            day["empty"] += int(empty)
            if action == "poll" and type(ev.get("yield_time_ms")) is int and 0 <= ev["yield_time_ms"] <= 300000:
                wait = waits[ev["yield_time_ms"]]
                wait["polls"] += 1
                wait["empty"] += int(empty)
        for batch in batches.values():
            label = calltrace.metric_model(batch[0].get("model"))
            _usage(batch, models[label], families)
    for model in models.values():
        total.update(model)
    total["multi_input"] = sum(f["multi_input"] for f in families.values())
    total["empty"] = sum(a.empty_polls for a in actions.values())
    total["persistent"] = len(processes)
    processes.sort(key=lambda p: p["start"], reverse=True)
    return {"days": days, "history": history, "total": dict(total),
            "daily": [{"date": k, **daily[k]} for k in sorted(daily)],
            "models": [{"model": k, **models[k]} for k in sorted(models)],
            "actions": [{"action": k, **a.summary()} for k, a in sorted(actions.items())],
            "families": [{"program": k, **f} for k, f in sorted(families.items(), key=lambda it: -it[1]["starts"])],
            "waits": [{"ms": k, **waits[k]} for k in sorted(waits)], "processes": processes[:100]}
