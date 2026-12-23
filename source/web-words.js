  // The strings here describe controls and workbench states, not session content.
  Object.assign(zh, {
    "Back to previous list": "返回上一列表", "Close search": "关闭搜索",
    "Back to conversation": "返回会话", "Open workspace tools": "打开工作区工具",
    "No session matches.": "没有匹配的会话。", "Searching…": "正在搜索…",
    "Suggestions": "建议", "draft in its input": "有未发送草稿", "working": "运行中", "pinned": "已置顶",
    "(no title)": "（无标题）", "Project menu": "项目菜单", "path copied": "已复制路径",
    "Native shortcut settings could not be updated.": "无法更新桌面快捷键设置。",
    "Desktop recovery backup could not be saved. Check disk space.": "无法保存桌面恢复备份，请检查磁盘空间。",
    "Find in this conversation": "在当前会话中查找", "New content · Back to latest ↓": "有新内容 · 回到最新 ↓",
    "Restart local service?": "要重启本地服务吗？", "Restart": "重启",
    "Running agent tasks block restart. Local terminals will be closed. Conversations and saved drafts are kept.":
      "有任务运行时不能重启。重启会关闭本地终端，但会保留会话和已保存的草稿。",
    "Reset invalid configuration?": "要重置无效的配置吗？", "Back up & reset": "备份并重置",
    "The original file is backed up, never discarded.": "原文件会备份，不会丢弃。",
    "Close terminal": "关闭终端", "take back": "撤回",
    "Back into the input, before the model reads it": "在模型读取前撤回到输入框",
    "This image could not be read back": "无法取回这张图片",
    "Freehand talks to the service directly, with your own account or key.": "Freehand 使用你的账号或密钥直接连接服务。",
    "Pick the service you have an account with to start.": "请选择你已有账号的服务以开始使用。",
    "Use your ChatGPT plan": "使用你的 ChatGPT 订阅", "Claude models": "Claude 模型", "More services": "更多服务",
  });
  patterns.push(
    [/^Archived sessions \((\d+)\)…$/, "已归档会话（$1）…"],
    [/^Menu of (.+)$/, "$1的菜单"],
    [/^Queued for after this turn: (.+)$/s, "当前轮结束后发送：$1"],
    [/^Waiting to be sent: (.+)$/s, "等待发送：$1"],
  );
