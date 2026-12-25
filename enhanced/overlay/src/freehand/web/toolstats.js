"use strict";

function renderToolStats(pane) {
  const tr = (en, zh) => document.documentElement.lang === "zh-CN" ? zh : en;
  const fmt = n => (n ?? 0).toLocaleString();
  const ratio = (a, b) => b ? `${fmt(a)} / ${fmt(b)}` : "—";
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
    read: tr("Read files", "文件读取"), search: tr("Search / list", "搜索与列举"), edit: tr("Write files", "文件修改"),
    environment: tr("Environment", "环境探测与设置"), dependencies: tr("Dependencies", "依赖管理"),
    test: tr("Test / lint", "测试与检查"), build: tr("Build", "构建编译"), status: tr("Git state", "版本状态"),
    diagnose: tr("Diagnostics", "系统诊断"), script: tr("Script / shell", "脚本与解释器"),
    unclassified: tr("Not measured", "缺少分类"),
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
  function ledger(container, items) {
    const grid = el("dl", "ta-ledger");
    for (const [key, value] of items) {
      const cell = el("div");
      cell.append(el("dt", "", key), el("dd", "", typeof value === "number" ? fmt(value) : value));
      grid.append(cell);
    }
    container.append(grid);
  }
  function quality(data) {
    const {quality: q, total: t, dispatch: d} = data, panel = el("section", "ta-quality");
    const coverage = q.journal ? `${(100 * q.matched / q.journal).toFixed(1)}%` : "—";
    panel.append(el("h3", "", tr("Sample completeness", "样本完整性")));
    ledger(panel, [[tr("Native calls", "原生调用"), q.native], [tr("From history", "历史补回"), t.historical || 0],
      [tr("Matched / journal", "原生匹配 / 日志调用"), ratio(q.matched, q.journal)],
      [tr("Journal coverage", "原生覆盖率"), coverage]]);
    panel.append(note(data.history
      ? tr("Coverage compares native calls to eligible journal entries, not all proposed calls.",
           "覆盖率只对照已开启指标、可核对的会话日志，不代表所有模型提议。")
      : tr("Journal not read. Select Include older sessions to check coverage and fill older fields.",
           "未读取会话日志。勾选「包含旧记录」可核对覆盖率，补回历史调用和缺失的分类。")));
    if (d) {
      ledger(panel, [[tr("Proposed", "模型提出"), d.proposed], [tr("Dispatched", "已分派"), d.dispatched],
        [tr("Written", "成功写入"), d.written], [tr("Not dispatched", "未分派"), d.undispatched],
        [tr("Write failures", "写入失败"), d.write_failures]]);
      panel.append(note(tr(`Only ${fmt(d.batches)} recorded batches, by batch end. Older versions had no counts.`,
        `仅含有批次记录的 ${fmt(d.batches)} 次回复，按批次结束时间统计。旧版本无此记录。`)));
    }
    const issues = q.duplicates + q.duplicate_batches + q.invalid_rows + q.read_errors + (d?.write_failures || 0);
    const more = el("details", "ta-checks");
    more.open = issues > 0 || !!q.no_request_trace;
    more.append(el("summary", "", tr("Data checks and missing fields", "对账详情与缺失字段")));
    ledger(more, [[tr("Duplicate calls", "重复记录"), q.duplicates], [tr("Duplicate batches", "重复批次"),
      q.duplicate_batches], [tr("Invalid rows", "损坏行"), q.invalid_rows], [tr("Read errors", "读取失败"), q.read_errors],
      [tr("Incomplete responses", "不完整回复"), t.incomplete_batches || 0],
      [tr("Missing outcomes", "未观测到结果"), q.unobserved], [tr("Missing durations", "缺少耗时"), q.missing_duration],
      [tr("No native usage", "缺少原生用量"), (t.calls || 0) - q.native_measured],
      [tr("Truncation unknown", "截断未知"), q.missing_truncation],
      [tr("Delivery unknown", "输入送达未知（含 Ctrl+C）"), q.unknown_delivery],
      [tr("Other / missing program", "其他或缺少程序"), q.other_program],
      [tr("Missing behavior", "缺少行为分类"), q.missing_behavior],
      [tr("Without task scope", "缺少任务边界"), q.unscoped],
      [tr("Native only", "未匹配日志的原生调用"), q.unmatched_native ?? "—"],
      [tr("No request trace", "缺请求追踪的会话"), q.no_request_trace ?? "—"]]);
    more.append(note(tr("Rows without usable dates are counted across the files read. Unknowns are not successes.",
      "无有效日期的坏行按所读文件全量计数。缺少记录不代表正常或成功。")));
    panel.append(more);
    body.append(panel);
  }
  function behavior(data, count, output) {
    const {behaviors, recovery: r, quality: q} = data;
    const kind = tr("Behavior", "行为"), sessions = tr("Chats", "会话数");
    table(tr("Tool behavior", "行为分析"), [kind, count, sessions, tr("Top chat", "单会话最高占比"),
      tr("Signals", "异常信号"),
      tr("Empty / known", "无输出 / 已知"), tr("Tool time", "工具总耗时"), output],
      behaviors.map(b => [label(b.behavior), b.calls, b.sessions,
        `${Math.round(100 * b.peak_session_calls / b.calls)}%`, b.failures, ratio(b.no_output, b.outputs),
        secs(b.duration_ms), b.output_tokens ?? "—"]),
      tr(`Leading operation only. ${fmt(q.mixed_behavior_tokens)} mixed-response tokens not assigned to a behavior.`,
         `只按开头操作估计行为。混合行为回复的 ${fmt(q.mixed_behavior_tokens)} 个输出 Token 不分摊到各行为。`));
    table(tr("Repeated commands", "重复命令与重试"), [kind, tr("Repeats / eligible", "重复 / 可比"),
      tr("Retries", "异常后重试"), tr("Same outcome", "同状态及退出码"), tr("Retry OK", "重试正常退出")],
      behaviors.filter(b => b.comparable).map(b => [label(b.behavior), ratio(b.repeats, b.comparable),
        b.retries || 0, b.same_failure || 0, b.retry_ok || 0]),
      tr("Exact command and launch mode within one submission. Same-response repeats are not retries.",
         "同一用户请求内，命令全文和启动模式均相同才算重复。同一回复中的重复不算重试。"));
    body.append(el("h3", "", tr("After an error signal", "异常恢复链")));
    if (!r.eligible_responses) {
      body.append(note(tr("No complete, task-scoped tool responses. Try including older sessions.",
        "暂无带任务边界且结果完整的工具回复，可尝试勾选「包含旧记录」。")));
      return;
    }
    const panel = el("div", "ta-recovery");
    ledger(panel, [[tr("Eligible responses", "可分析回复"), r.eligible_responses],
      [tr("Chains", "异常链"), r.chains], [tr("Non-zero only at start", "仅非零退出触发"), r.nonzero_only],
      [tr("Longest streak", "最长连续异常回复"), r.longest_streak],
      [tr("Later clean exit", "后续正常退出"), r.followed_by_ok],
      [tr("Not observed", "未观测到后续正常退出"), r.chains - r.followed_by_ok],
      [tr("Mean elapsed", "平均后续耗时"), secs(r.timed ? r.elapsed_ms / r.timed : null)],
      [tr("Follow-up tokens", "后续输出 Token"), r.output_tokens ?? "—"],
      [tr("Usage coverage", "用量覆盖"), ratio(r.measured, r.followed_by_ok)]]);
    body.append(panel, note(tr(
      "Within a submission: from an error or non-zero exit to the next clean response with a normal exit. "
        + "Count later tool replies once and only sum complete usage. "
        + "A search miss may be normal; OK does not prove a fix.",
      "同一请求内，从异常回复结束到后续首次无异常且有正常退出。仅累计后续工具回复，每次计一次，只汇总用量完整的链。"
        + "搜索未命中也可能非零退出；后续正常退出不证明问题已解决。")));
  }
  function draw(data) {
    const t = data.total;
    body.replaceChildren();
    if (!t.calls) {
      quality(data);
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
    if (t.possible_multi_input) {
      body.append(note(tr(`${t.possible_multi_input} more terminals may have been reused. Delivery is unconfirmed.`,
                          `另有 ${t.possible_multi_input} 个进程可能收到多次输入，但缺少送达记录。`)));
    }
    quality(data);
    behavior(data, count, output);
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
      reused, tr("Possible", "另有待确认"), empty], data.families.map(f => [label(f.program), f.starts,
        f.program === "other" ? "—" : f.repeat_starts || 0, f.persistent || 0, f.multi_input || 0,
        f.possible_multi_input || 0, f.empty || 0]),
      tr("At least two confirmed writes, not polls or Ctrl+C. Possible means delivery was not recorded.",
         "多次输入只计至少两次已确认写入，不含轮询或 Ctrl+C。送达未知的候选进程单列，不计入已确认。"));
    table(tr("Output by program", "按程序查看模型输出"), [program, tr("Command characters", "命令字符数"), output,
      emptyTokens], data.families.map(f => [label(f.program), f.command_chars, f.output_tokens ?? "—",
        f.output_tokens == null ? "—" : f.empty_tokens || 0]),
      tr("Tokens only for responses tied to a single program family. Command length is not a token estimate.",
         "只归入整批工具都属于同一程序类别的回复用量。命令长度是字符数，并非 Token 估算。"));
    table(tr("Recent terminals", "最近的持久进程"), [tr("Chat · turn:call", "会话 · 轮次:调用"), program,
      names.input, tr("Unconfirmed", "待确认输入"), names.poll, empty, tr("Max streak", "最长连空"), output, emptyTokens,
      "Ctrl+C", tr("Lifetime", "寿命"), tr("Exit", "退出")],
      data.processes.map(p => [`#${p.session} · ${p.turn}:${p.index}`, label(p.program), p.inputs,
        p.uncertain_inputs, p.polls, p.empty,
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
      tr("Outcomes", "状态分布")], data.actions.map(a => [label(a.action), a.calls, a.p50_ms ?? "—",
        a.p95_ms ?? "—", a.truncated,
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
      if (!report.quality) {
        body.replaceChildren(note(tr("Restart the Freehand backend to enable sample checks.",
                                    "请重启 Freehand 后端以启用新版样本核对。")));
        return;
      }
      draw(report);
      const {processes, ...summary} = report;
      save.disabled = !summary.total.calls && !summary.dispatch && !summary.quality.invalid_rows
        && !summary.quality.read_errors;
      save.onclick = () => saveBlob(new Blob([JSON.stringify(summary, null, 2)], {type: "application/json"}),
                                    `freehand-tools-${report.days}d.json`);
    } catch (err) {
      if (id === revision) body.replaceChildren(note(err.message));
    }
  }
  days.onchange = scope.onchange = history.onchange = refresh.onclick = load;
  load();
}
