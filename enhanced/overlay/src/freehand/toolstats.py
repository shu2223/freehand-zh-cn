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
FAILURES = ("error", "timeout", "invalid", "blocked", "unknown_tool", "unknown_session", "session_limit",
            "busy", "input_limit", "input_blocked")


def _known(value: Any) -> bool:
    return type(value) is int and 0 <= value < 2**53


def _number(value: Any) -> int:
    return value if _known(value) else 0


def _ms(seconds: Any) -> int | None:
    return round(seconds * 1000) if type(seconds) in (float, int) and 0 <= seconds < 1e10 else None


def _historical(d: Path, since: float, quality: Counter) -> Iterator[Row]:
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
    first = next((r.get("ts") for r in stats._lines(requests, quality)
                  if isinstance(r, dict) and r.get("kind") == "request"), None)
    if type(first) not in (int, float) or not 0 <= first < 1e11:
        if journal.is_file():
            quality["no_request_trace"] += 1
        return
    patterns = calltrace.ToolPatterns()
    terminals: dict[str, str] = {}
    batch: list[Row] = []
    model = None
    pending = None
    for ev in stats._lines(journal, quality):
        if not isinstance(ev, dict) or type(ev.get("ts")) not in (int, float) or ev["ts"] < first:
            continue
        kind = ev.get("kind")
        if kind in ("user", "interrupt", "finish", "turn_end"):
            patterns = calltrace.ToolPatterns()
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
            pending = dict(ts=ev["ts"], action=action, status="unobserved", duration_ms=None, turn=turn, index=index,
                           request=model.get("request"), model=base_model(model.get("request_model")),
                           model_output_tokens=model.get("output_tokens"), model_ms=_ms(model.get("latency_s")),
                           legacy=True)
            command = args.get("command")
            pending.update(patterns.observe(action, command, turn, index))
            if action in ("bash", "launch"):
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
            elif type(ev.get("exit_code")) is int:
                status = "ok" if ev["exit_code"] == 0 else "nonzero"
            else:
                status = "unobserved"
            pending.update(ts=ev["ts"], status=status, duration_ms=_ms(ev.get("duration_s")),
                           exit_code=ev.get("exit_code"), output_chars=ev.get("chars"))
            pending = None
    for row in batch:
        row["batch_size"] = len(batch)
        if since <= row["ts"] < 1e11:
            yield row


def _events(d: Path, since: float, history: bool, quality: Counter) -> list[Row]:
    rows = list(stats.tool_events(d, since, quality))
    quality["native"] += len(rows)
    for row in rows:
        row.pop("legacy", None)
        row.pop("process", None)
        if row["status"] not in (*EXITS, *FAILURES, "running"):
            row["status"] = "unobserved"
        quality["native_measured"] += int(_known(row.get("model_output_tokens")))
    if history:
        # A missing field can be backfilled, but a precise timestamp or an explicit unknown must not be replaced.
        keys = {stats.tool_key(r): r for r in rows}
        seen = set()
        for old in _historical(d, since, quality):
            key = stats.tool_key(old)
            if key is not None and key in seen:
                quality["duplicates"] += 1
                continue
            seen.add(key)
            quality["journal"] += 1
            current = keys.get(key) if key is not None else None
            if current is None:
                rows.append(old)
                continue
            quality["matched"] += 1
            if "model_ms" not in current and old["action"] == "interrupt":
                current["action"] = "interrupt"
            for field in ("program", "command_chars", "model_ms", "model_output_tokens", "request",
                          "task", "previous", "behavior"):
                if field in old:
                    current.setdefault(field, old[field])
    # Native rows are written after their journal event. A later call can already share the same clock tick.
    return sorted(rows, key=lambda r: (_number(r.get("turn")), _number(r.get("index")), r["ts"]))


def _dispatch(d: Path, since: float, counts: Counter, quality: Counter) -> None:
    # Batch end is independent of individual call times. Do not infer a write failure from a partial window.
    path = calltrace.trace_dir(d) / "tool-batches.jsonl"
    if path.is_symlink():
        return
    seen = set()
    for row in stats._lines(path, quality):
        if not isinstance(row, dict) or type(row.get("ts")) not in (float, int) or not 0 <= row["ts"] < 1e11:
            quality["invalid_rows"] += 1
            continue
        if row["ts"] < since:
            continue
        proposed, dispatched, written = (row.get(k) for k in ("proposed", "dispatched", "written"))
        turn = _number(row.get("turn"))
        if (not turn or not all(_known(n) for n in (proposed, dispatched, written))
                or not 0 <= written <= dispatched <= proposed or not proposed):
            quality["invalid_rows"] += 1
            continue
        if turn in seen:
            quality["duplicate_batches"] += 1
            continue
        seen.add(turn)
        counts.update(batches=1, proposed=proposed, dispatched=dispatched, written=written,
                      undispatched=proposed - dispatched, write_failures=dispatched - written)


def _exits(d: Path) -> dict[str, Row]:
    path = calltrace.trace_dir(d) / "terminal-exits.jsonl"
    if path.is_symlink():
        return {}
    return {ev["terminal"]: ev for ev in stats._lines(path) if isinstance(ev, dict)
            and isinstance(ev.get("terminal"), str) and ev.get("status") in EXITS}


def _complete(batch: list[Row]) -> bool:
    return all(_known(r.get("batch_size")) and r["batch_size"] == len(batch) and _number(r.get("index")) == i
               for i, r in enumerate(batch, 1))


def _usage(batch: list[Row], model: Counter, families: dict[str, Counter]) -> None:
    # A parallel batch is one response. A mix of polls and useful work is not a poll-only response.
    first = batch[0]
    model["responses"] += 1
    if _known(first.get("model_ms")):
        model["model_ms"] += first["model_ms"]
    known = _known(first.get("model_output_tokens"))
    tokens = _number(first.get("model_output_tokens"))
    model["measured"] += int(known)
    model["output_tokens"] += tokens
    if not _complete(batch):
        model["incomplete_batches"] += 1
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
    if known and len(programs) > 1:
        model["mixed_program_tokens"] += tokens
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
                                      index=index, start=ev["ts"] - _number(ev.get("duration_ms")) / 1000,
                                      status="unobserved", inputs=0, uncertain_inputs=0, interrupts=0, polls=0,
                                      empty=0, streak=0, longest=0, output_chars=0)
        proc = terminals.get(key)
        ev["family"] = proc["program"] if proc else family if action == "bash" and started else None
        if proc:
            ev["process"] = proc
            if action == "input" and status in (*EXITS, "running"):
                if ev.get("sent") is True:
                    proc["inputs"] += 1
                elif ev.get("sent") is not False:
                    proc["uncertain_inputs"] += 1
            if action == "interrupt" and ev.get("sent") is not False and status in (*EXITS, "running"):
                proc["interrupts"] += 1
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
        family["possible_multi_input"] += int(proc["inputs"] < 2 <= proc["inputs"] + proc["uncertain_inputs"])
        family["inputs"] += proc["inputs"]
        family["empty"] += proc["empty"]
        total["timeouts"] += int(proc["status"] == "timeout")
        total["interrupts"] += proc["interrupts"]
        yield proc


def _failure(row: Row) -> bool:
    # Interrupting a process can itself produce a non-zero exit. A search miss may also be intentional.
    return row["status"] in FAILURES or (row["status"] == "nonzero" and row["action"] not in ("interrupt", "close"))


def _behaviors(events: list[Row], behaviors: dict[str, Counter], quality: Counter) -> None:
    seen: dict[str, Row] = {}
    per_session: Counter = Counter()
    for ev in events:
        action = ev["action"]
        kind = action
        if action in ("bash", "launch"):
            kind = ev.get("behavior") if ev.get("behavior") in calltrace.BEHAVIORS else "unclassified"
            quality["other_program"] += int(ev.get("program") not in calltrace.PROGRAMS)
            quality["missing_behavior"] += int(kind == "unclassified")
        ev["category"] = kind
        group = behaviors[kind]
        group["sessions"] += int(not per_session[kind])
        per_session[kind] += 1
        group["peak_session_calls"] = max(group["peak_session_calls"], per_session[kind])
        group["calls"] += 1
        group["failures"] += int(_failure(ev))
        group["nonzero"] += int(ev["status"] == "nonzero")
        if _known(ev.get("output_chars")):
            group["outputs"] += 1
            group["no_output"] += int(ev["output_chars"] == 0)
        if _known(ev.get("duration_ms")):
            group["timed"] += 1
            group["duration_ms"] += ev["duration_ms"]
        else:
            quality["missing_duration"] += 1
        if action in ("input", "interrupt") and type(ev.get("sent")) is not bool:
            quality["unknown_delivery"] += 1
        quality["unobserved"] += int(ev["status"] == "unobserved")
        quality["missing_truncation"] += int(type(ev.get("truncated")) is not bool)
        key, task = stats.tool_key(ev), _number(ev.get("task"))
        if not task or not key:
            quality["unscoped"] += 1
            continue
        if action not in ("bash", "launch") or not _number(ev.get("command_chars")):
            continue
        group["comparable"] += 1
        link = ev.get("previous")
        prev = seen.get(link) if isinstance(link, str) else None
        seen[f"{key[0]}:{key[1]}"] = ev
        if not prev or prev["task"] != task or prev["action"] != action:
            continue
        group["repeats"] += 1
        # Multiple calls in a response were chosen before any of its outcomes were available.
        if prev["turn"] < key[0] and _failure(prev):
            group["retries"] += 1
            group["retry_ok"] += int(ev["status"] == "ok")
            same_code = ev.get("exit_code") == prev.get("exit_code")
            group["same_failure"] += int(ev["status"] == prev["status"] and same_code)


def _recovery(batches: list[list[Row]], recovery: Counter) -> None:
    """One chain at a time per submission. A subsequent clean exit is a signal, not proof of task success."""
    active = None
    tokens, measured = 0, True
    last_task = last_turn = streak = 0
    for batch in batches:
        first = batch[0]
        task, turn = _number(first.get("task")), _number(first.get("turn"))
        if task != last_task or turn != last_turn + 1:
            active, streak = None, 0
        last_task, last_turn = task, turn
        if (not task or not turn or not _complete(batch)
                or any(r.get("task") != task or r["status"] in ("unobserved", "cancelled") for r in batch)):
            active, streak = None, 0
            continue
        recovery["eligible_responses"] += 1
        end = max(r["ts"] for r in batch)
        failed = any(_failure(r) for r in batch)
        streak = streak + 1 if failed else 0
        recovery["longest_streak"] = max(recovery["longest_streak"], streak)
        if active is None:
            if failed:
                recovery["chains"] += 1
                recovery["nonzero_only"] += int(not any(r["status"] in FAILURES for r in batch))
                active = end
                tokens, measured = 0, True
            continue
        # Only subsequent tool responses count, and each response's output belongs to the chain once.
        measured = measured and _known(first.get("model_output_tokens"))
        tokens += _number(first.get("model_output_tokens"))
        if not failed and any(r["status"] == "ok" and r["action"] not in ("close", "interrupt") for r in batch):
            recovery["followed_by_ok"] += 1
            if end >= active:
                recovery["timed"] += 1
                recovery["elapsed_ms"] += round((end - active) * 1000)
            if measured:
                recovery["measured"] += 1
                recovery["output_tokens"] += tokens
            active = None


def analyze(days: int, history: bool = False, sid: str = "") -> Row:
    since = time.time() - days * 86400
    actions: dict[str, stats.ToolTotals] = defaultdict(stats.ToolTotals)
    models: dict[str, Counter] = defaultdict(Counter)
    families: dict[str, Counter] = defaultdict(Counter)
    waits: dict[int, Counter] = defaultdict(Counter)
    daily: dict[str, Counter] = defaultdict(Counter)
    total = Counter(calls=0, timeouts=0, interrupts=0)
    processes: list[Row] = []
    behaviors: dict[str, Counter] = defaultdict(Counter)
    quality = Counter(native=0, native_measured=0, duplicates=0, duplicate_batches=0, invalid_rows=0, read_errors=0,
                      unobserved=0, missing_duration=0, missing_truncation=0, unknown_delivery=0, other_program=0,
                      missing_behavior=0, unscoped=0)
    if history:
        quality.update(journal=0, matched=0, no_request_trace=0)
    dispatch: Counter = Counter()
    recovery = Counter(eligible_responses=0, chains=0, nonzero_only=0, followed_by_ok=0, longest_streak=0, measured=0)
    root = session.sessions_dir()
    for d in sorted(root.glob("*")):
        if (sid and d.name != sid) or d.is_symlink() or not d.is_dir() or calltrace.trace_dir(d).is_symlink():
            continue
        _dispatch(d, since, dispatch, quality)
        events = _events(d, since, history, quality)
        if not events:
            continue
        total["sessions"] += 1
        processes.extend(_processes(d, events, families, total))
        _behaviors(events, behaviors, quality)
        batches: dict[tuple[int, int], list[Row]] = defaultdict(list)
        for i, ev in enumerate(events, 1):
            action = ev["action"]
            turn = _number(ev.get("turn"))
            batches[turn or -i, _number(ev.get("request"))].append(ev)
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
            batch.sort(key=lambda r: _number(r.get("index")))
            first = batch[0]
            label = calltrace.metric_model(first.get("model"))
            _usage(batch, models[label], families)
            if _complete(batch) and _known(first.get("model_output_tokens")):
                categories = {r["category"] for r in batch}
                if len(categories) == 1:
                    behaviors[first["category"]]["output_tokens"] += first["model_output_tokens"]
                else:
                    quality["mixed_behavior_tokens"] += first["model_output_tokens"]
        _recovery(list(batches.values()), recovery)
    for model in models.values():
        total.update(model)
    if history:
        quality["unmatched_native"] = quality["native"] - quality["matched"]
    total["multi_input"] = sum(f["multi_input"] for f in families.values())
    total["possible_multi_input"] = sum(f["possible_multi_input"] for f in families.values())
    total["empty"] = sum(a.empty_polls for a in actions.values())
    total["persistent"] = len(processes)
    processes.sort(key=lambda p: p["start"], reverse=True)
    return {"days": days, "history": history, "total": dict(total), "quality": dict(quality),
            "dispatch": dict(dispatch) if dispatch else None, "recovery": dict(recovery),
            "behaviors": [{"behavior": k, **b} for k, b in sorted(behaviors.items(), key=lambda it: -it[1]["calls"])],
            "daily": [{"date": k, **daily[k]} for k in sorted(daily)],
            "models": [{"model": k, **models[k]} for k in sorted(models)],
            "actions": [{"action": k, **a.summary()} for k, a in sorted(actions.items())],
            "families": [{"program": k, **f} for k, f in sorted(families.items(), key=lambda it: -it[1]["starts"])],
            "waits": [{"ms": k, **waits[k]} for k in sorted(waits)], "processes": processes[:100]}
