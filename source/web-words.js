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
    "Dismiss": "关闭提示", "Could not reach the clipboard": "无法访问剪贴板",
    "Diagnostics copied": "已复制诊断信息", "Searching conversations…": "正在搜索会话…",
    "Open one, then Unarchive it from its menu to list it again.": "打开一个会话，再从它的菜单中取消归档，即可重新显示在列表中。",
    "That session is not here: deleted, or from another machine.": "找不到该会话：它可能已被删除，或来自另一台设备。",
    "Moved to the trash": "已移入废纸篓", "Undo these changes?": "撤销这些改动？",
    "There is no session yet": "还没有会话", "No session yet": "还没有会话",
    "Nothing to copy yet": "还没有可复制的内容", "Nothing to go back to yet": "还没有可回退的内容",
    "No file has changed since your last message": "自上一条消息以来，文件没有改动",
    "Branched into a new chat": "已从此处创建新会话",
    "Removed from the sidebar; its sessions are kept": "已从侧栏移除，其会话仍会保留",
    "Bash command": "Bash 命令", "Command output": "命令输出", "Work details": "工作详情",
    "Rewind the conversation to before your last message and send it again": "回退到上一条消息发出之前，再次发送该消息",
    "Write a command after ! to run it in your shell (!! keeps its output from the model).":
      "在 ! 后输入命令可在 Shell 中运行（用 !! 可让模型看不到命令输出）。",
    "Save a copy": "保存副本", "Move to project": "转为项目", "Copy or move working files?": "复制还是移动工作文件？",
    "Copy (keep original)": "复制（保留原文件）", "Move files": "移动文件",
    ["Choose a new absolute project folder. Files will be copied or moved there. "
      + "You will choose how to preserve the original files next."]:
      "请输入新项目文件夹的绝对路径。文件将复制或移动到那里；下一步可以选择是否保留原文件。",
    ["The original conversation and its context stay in place. Moving leaves its working folder empty and old file "
      + "links may no longer work. Shared workspaces can only be copied."]:
      "原会话及其上下文会保留。移动后原工作目录将清空，旧文件链接可能失效。共享工作区只能复制。",
    "Project ready. Start a new conversation there; the original conversation history is preserved.":
      "项目已就绪，可以在那里新建会话。原会话记录会保留。",
    "Override service_tier": "覆盖服务级别（service_tier）", "Replace skill?": "替换技能？",
    "Use your ChatGPT plan": "使用你的 ChatGPT 订阅", "Claude models": "Claude 模型", "More services": "更多服务",
  });
  patterns.push(
    [/^Archived in (.+)$/, "$1 中的归档会话"],
    [/^Running: (\d+)$/, "运行中：$1"], [/^Needs review: (\d+)$/, "待查看：$1"],
    [/^Archived sessions \((\d+)\)…$/, "已归档会话（$1）…"],
    [/^Menu of (.+)$/, "$1的菜单"],
    [/^Queued for after this turn: (.+)$/s, "当前轮结束后发送：$1"],
    [/^Waiting to be sent: (.+)$/s, "等待发送：$1"],
  );
