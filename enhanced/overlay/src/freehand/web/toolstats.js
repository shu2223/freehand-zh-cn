"use strict";

function renderToolStats(pane) {
  const tr = (en, zh) => document.documentElement.lang === "zh-CN" ? zh : en;
  const fmt = n => (n ?? 0).toLocaleString();
  const secs = n => n == null ? "—" : `${(n / 1000).toFixed(2)} s`;
  const note = text => el("p", "ta-note", text);
  const box = el("div", "ta"), tools = el("div", "ta-tools"), body = el("div", "ta-body");
  pane.append(box);
  const days = el("select", "ta-days"), scope = el("select", "ta-scope");
  days.setAttribute("aria-label", tr("Report period", "统计周期"));
  for (const n of [1, 7, 30, 90]) {
    days.add(new Option(n === 1 ? tr("Last 24 hours", "最近 24 小时") : tr(`Last ${n} days`, `最近 ${n} 天`), n));
  }
  days.value = "7";
  scope.setAttribute("aria-label", tr("Report scope", "统计范围"));
  scope.add(new Option(tr("All conversations", "全部会话"), ""));
  if (view.session) scope.add(new Option(tr("This conversation", "当前会话"), view.session));
  const refresh = el("button", "btn ta-refresh", tr("Refresh", "刷新"));
  const save = el("button", "btn ta-export", tr("Export summary", "导出汇总"));
  const history = el("input", "ta-history"), opt = el("label", "ta-opt");
  history.type = "checkbox";
  opt.append(history, tr("Include older sessions by reading local event logs (not saved or uploaded)",
                         "包含旧记录：在本机读取会话事件日志，仅本次分析，不另存或上传"));
  tools.append(days, scope, refresh, save);
  box.append(tools, opt, body);
  const names = {
    bash: "Bash", launch: tr("Launch", "启动终端"), input: tr("Input", "输入"), poll: tr("Poll", "轮询"),
    close: tr("Close", "关闭"), interrupt: "Ctrl+C", other: tr("Other", "其他"), unknown: tr("Unknown", "未知"),
    running: tr("Running", "运行中"), closed: tr("Closed", "主动关闭"), cancelled: tr("Cancelled", "已中断"),
    ok: tr("OK", "正常退出"), timeout: tr("Timeout", "超时"), error: tr("Error", "错误"),
    nonzero: tr("Non-zero", "非零退出"), unobserved: tr("Not observed", "未观测到"), invalid: tr("Invalid", "参数错误"),
    unknown_session: tr("Missing terminal", "终端失效"), session_limit: tr("Session limit", "终端已满"),
    blocked: tr("Blocked", "被拦截"), unknown_tool: tr("Unknown tool", "未知工具"), busy: tr("Busy", "忙碌"),
    input_limit: tr("Input limit", "输入过长"), input_blocked: tr("Input blocked", "输入阻塞"),
  };
  const label = key => Object.hasOwn(names, key) ? names[key] : key;
  function table(title, columns, rows, hint) {
    if (!rows.length) return;
    const scroll = el("div", "ta-scroll"), grid = el("table"), header = grid.createTHead().insertRow();
    grid.setAttribute("aria-label", title);
    for (const column of columns) header.append(el("th", "", column));
    const list = grid.createTBody();
    for (const values of rows) {
      const row = list.insertRow();
      for (const v of values) row.insertCell().textContent = typeof v === "number" ? fmt(v) : v;
    }
    scroll.append(grid);
    body.append(el("h3", "", title), scroll);
    if (hint) body.append(note(hint));
  }
  function draw(data) {
    const t = data.total;
    body.replaceChildren();
    if (!t.calls) {
      body.append(el("div", "card empty", tr("No tool calls recorded for this selection.", "所选范围内还没有工具记录。")),
        note(tr("New measurements follow persistent_exec unless overridden by tool_metrics.",
                "默认记录已启用持久执行的会话。可在配置中用 tool_metrics 单独开关。")));
      return;
    }
    const count = tr("Calls", "调用次数"), starts = tr("Terminals", "持久进程"), program = tr("Program", "程序");
    const output = tr("Output tokens", "输出 Token"), empty = tr("Empty polls", "空轮询");
    const reused = tr("Multiple inputs", "多次输入进程"), cards = el("div", "ta-cards");
    const emptyTokens = tr("Empty-only tokens", "纯空轮询 Token");
    for (const [name, value] of [[count, t.calls], [starts, t.persistent], [reused, t.multi_input],
      [empty, t.empty], [output, t.measured ? t.output_tokens : null],
      [emptyTokens, t.measured ? t.empty_tokens : null]]) {
      const card = el("div");
      card.append(el("span", "", name), el("strong", "", value === null ? "—" : fmt(value)));
      cards.append(card);
    }
    body.append(cards, note(tr(
      `${t.sessions} chats · ${t.timeouts} terminal timeouts · ${t.interrupts} Ctrl+C · ${t.historical} older calls`,
      `${t.sessions} 个会话 · ${t.timeouts} 次进程超时 · ${t.interrupts} 次 Ctrl+C · ${t.historical} 条旧记录`)));
    const candidates = data.families.filter(f => f.repeat_starts &&
      ["python", "node", "sqlite3", "psql", "mysql", "redis-cli", "ruby", "pwsh", "powershell", "bash", "sh", "zsh"]
        .includes(f.program));
    if (candidates.length) {
      const tip = el("div", "ta-tip");
      tip.append(el("b", "", tr("Review repeated starts", "值得检查的重复启动")),
        el("div", "", candidates.map(f => `${f.program} × ${f.repeat_starts}`).join("  ·  ")),
        note(tr("Restarts within a chat, beyond the first. Check task and state compatibility before reusing.",
                "同一会话中首次以外的启动次数。需确认任务、环境和状态相容，不能据此直接合并。")));
      body.append(tip);
    }
    table(tr("Process reuse", "进程复用"), [program, tr("Starts", "启动"), tr("Repeats", "重复启动"), starts,
      reused, empty], data.families.map(f => [label(f.program), f.starts, f.program === "other" ? "—" :
        f.repeat_starts || 0, f.persistent || 0, f.multi_input || 0, f.empty || 0]),
      tr("Leading program only. Multiple inputs means at least two writes, not polls or Ctrl+C.",
         "仅识别首个程序。多次输入指同一进程收到至少两次普通输入，不含轮询或 Ctrl+C。"));
    table(tr("Output by program", "按程序查看模型输出"), [program, tr("Command characters", "命令字符数"), output,
      emptyTokens], data.families.map(f => [label(f.program), f.command_chars, f.output_tokens ?? "—",
        f.output_tokens == null ? "—" : f.empty_tokens || 0]),
      tr("Tokens only for responses tied to a single program family. Command length is not a token estimate.",
         "只归入整批工具都属于同一程序类别的回复用量。命令长度是字符数，并非 Token 估算。"));
    table(tr("Recent terminals", "最近的持久进程"), [tr("Chat · turn:call", "会话 · 轮次:调用"), program,
      names.input, names.poll, empty, tr("Max streak", "最长连空"), output, emptyTokens,
      "Ctrl+C", tr("Lifetime", "寿命"), tr("Exit", "退出")],
      data.processes.map(p => [`#${p.session} · ${p.turn}:${p.index}`, label(p.program), p.inputs, p.polls, p.empty,
        p.longest, p.output_tokens ?? "—", p.empty_tokens ?? "—", p.interrupts, secs(p.lifetime_ms), label(p.status)]),
      tr("Up to 100 starts, newest first. Chat numbers are local to this report. Missing exit does not mean running.",
         "按启动时间倒序，最多 100 个。会话编号只在本报表内有效；未观测到退出不等于仍在运行。"));
    table(tr("Model output", "模型输出"), [tr("Model", "模型"), tr("Responses", "回复数"), output,
      tr("Empty-only", "纯空轮询回复"), tr("Their tokens", "对应 Token"), tr("Model time", "响应总耗时")],
      data.models.map(m => [m.model, m.responses, m.measured ? m.output_tokens : "—", m.empty_responses || 0,
        m.measured ? m.empty_tokens || 0 : "—", secs(m.model_ms)]),
      tr(`Usage available for ${t.measured}/${t.responses} tool responses. Each response counts once, including `
        + "reasoning and accompanying text. Empty polls may be necessary; their tokens are not guaranteed savings.",
        `${t.measured}/${t.responses} 次含工具调用的回复有用量。每次回复只算一次，含随附文本及服务商计入的推理。`
        + "纯空轮询指该回复所有调用均无新输出且进程未退出，相关 Token 不等于可节省量。"));
    table(tr("Poll waits", "轮询等待"), [tr("Wait (ms)", "等待上限 (ms)"), names.poll, empty, tr("Empty share", "空轮询率")],
      data.waits.map(w => [w.ms, w.polls, w.empty, `${Math.round(100 * w.empty / w.polls)}%`]));
    table(tr("Tool outcomes", "工具调用结果"), [tr("Action", "动作"), count, "P50 ms", "P95 ms", tr("Cut", "截断"),
      tr("Outcomes", "状态分布")], data.actions.map(a => [label(a.action), a.calls, a.p50_ms, a.p95_ms, a.truncated,
        Object.entries(a.outcomes).map(([k, n]) => `${label(k)} ${n}`).join(" · ")]));
    const chart = el("div", "ta-trend"), max = Math.max(...data.daily.map(d => d.calls));
    for (const day of data.daily) {
      const row = el("div"), bar = el("span"), fill = el("i");
      bar.style.width = `${100 * day.calls / max}%`;
      fill.style.width = `${100 * day.empty / day.calls}%`;
      bar.append(fill);
      const track = el("div");
      track.append(bar);
      row.append(el("time", "", day.date), track, el("span", "", `${day.calls} / ${day.empty}`));
      chart.append(row);
    }
    body.append(el("h3", "", tr("Active days · calls / empty polls", "活跃日趋势 · 调用 / 空轮询")), chart);
  }
  let revision = 0;
  async function load() {
    const id = ++revision;
    save.disabled = true;
    body.replaceChildren(note(tr("Loading…", "加载中…")));
    const query = new URLSearchParams({days: days.value, session: scope.value, history: history.checked ? "1" : "0"});
    try {
      const report = await api(`/api/tool-stats?${query}`);
      if (id !== revision || !box.isConnected) return;
      draw(report);
      const {processes, ...summary} = report;
      save.disabled = !summary.total.calls;
      save.onclick = () => saveBlob(new Blob([JSON.stringify(summary, null, 2)], {type: "application/json"}),
                                    `freehand-tools-${report.days}d.json`);
    } catch (err) {
      if (id === revision) body.replaceChildren(note(err.message));
    }
  }
  days.onchange = scope.onchange = history.onchange = refresh.onclick = load;
  load();
}
