  // Only known messages produced by Freehand. Match a complete message, never fragments of command output.
  const serviceWords = {
    // Conversation, workspace and Trash operations.
    "Close this conversation's integrated terminals before deleting it.": "请先关闭此会话的集成终端，再删除会话。",
    "This session is working in another process. Stop it before deleting it.": "此会话正在另一个进程中运行，请先停止它再删除。",
    "No such session.": "找不到该会话。",
    "Open or create a conversation first.": "请先打开或新建一个会话。",
    "Conversation changed. Reopen it to see earlier messages.": "会话已更改，请重新打开以查看更早的消息。",
    "Conversation changed. Reopen it to see new messages.": "会话已更改，请重新打开以查看新消息。",
    "Something is running here.": "此处仍有任务在运行。",
    "A session is pinned or archived.": "会话已置顶或归档。",
    "A session already has this name; nothing was overwritten.": "已有同名会话，未覆盖任何内容。",
    "Invalid trash entry.": "无效的废纸篓条目。",
    "Type the session ID to permanently delete it.": "请输入会话 ID 确认永久删除。",
    "Select a workspace.": "请选择一个工作区。",
    "Type the workspace ID to confirm removal.": "请输入工作区 ID 确认移除。",
    "This workspace is still owned by sessions (including Trash). Restore or remove them first.":
      "此工作区仍被会话使用（包括废纸篓中的会话），请先恢复或移除这些会话。",
    "The working folder is missing. Restore it or start a conversation in another folder.":
      "工作目录已不存在。请恢复该目录，或在其他目录新建会话。",
    "Close terminals in this working folder before moving or removing it.": "移动或移除工作目录前，请先关闭其中的终端。",
    "A session is working in this folder.": "有会话正在此目录中工作。",
    "Which folder?": "请选择文件夹。",
    "Choose a sidebar list.": "请选择一个侧栏列表。",
    "Choose a project first.": "请先选择一个项目。",
    "That folder is not a project of the sidebar.": "该文件夹不在侧栏项目列表中。",
    "Choose an absolute destination path.": "请输入目标的绝对路径。",
    "The destination already exists. Choose a new name; nothing was overwritten.":
      "目标已存在，请换一个名称。未覆盖任何内容。",
    "The destination's parent folder does not exist.": "目标的上一级目录不存在。",
    "Choose a destination outside the source.": "目标位置不能在源目录内。",
    "Only No project workspaces can be moved here.": "这里只能移动无项目的工作区。",
    "Move the whole workspace, not a subdirectory.": "请移动整个工作区，而不是子目录。",
    "Confirm moving the files; the old conversation stays in place.": "请确认移动文件；原会话会保留。",
    ["This workspace is shared with another conversation or Trash entry. "
      + "Copy it instead, so the other conversation keeps its files."]:
      "此工作区与其他会话或废纸篓条目共用。请复制而不是移动，以保留其他会话的文件。",
    "This is a linked worktree. Manage its location in Git instead.": "这是已关联的 Git 工作树，请用 Git 管理其位置。",
    // Terminal and project scripts.
    "Close a terminal before opening another (maximum 12).": "终端数量已达上限（12 个），请先关闭一个再打开新的。",
    "No such terminal in this session.": "此会话中没有该终端。",
    "Terminal input must be text.": "终端输入必须是文本。",
    "Unknown terminal operation.": "未知的终端操作。",
    "A shell command is already running. Stop it before starting another.": "已有 Shell 命令在运行，请先停止它再运行新命令。",
    "There is no command.": "未提供命令。",
    "The operation timed out. Check the terminal before trying it again.": "操作超时，请检查终端后再重试。",
    "Project scripts belong to a project; this conversation has none.": "项目脚本必须关联项目；此会话未关联项目。",
    "Save up to 30 scripts.": "最多可保存 30 个脚本。",
    "Invalid script.": "脚本无效。",
    "Each script needs a name (up to 60 characters) and one command line.": "每个脚本需要一个名称（最多 60 个字符）和一行命令。",
    "A script is one command line of up to 4000 characters.": "脚本只能有一行命令，最多 4,000 个字符。",
    // Files and previews.
    "That is not a local file path.": "这不是本地文件路径。",
    "Invalid path.": "路径无效。",
    "That path is outside this working folder.": "该路径不在当前工作目录内。",
    "That path no longer exists.": "该路径已不存在。",
    ["This file is outside the session's working directory, its Git worktrees, "
      + "and the session or temporary directories."]: "此文件不在会话的工作目录、关联的 Git 工作树、会话目录或临时目录中。",
    "This file no longer exists, or is not a regular file.": "此文件已不存在，或不是普通文件。",
    "This file could not be found or read.": "找不到或无法读取此文件。",
    "Select a directory.": "请选择目录。",
    "This file is too large to download here. Use Show in folder instead.": "文件太大，无法在此下载。请改用「显示所在文件夹」。",
    "This file is too large to show as a diff.": "文件太大，无法显示差异。",
    "PDF preview is limited to 30 MB. Use Download or Open in app.": "PDF 预览仅支持不超过 30 MB 的文件。请下载或用应用打开。",
    "This file does not look like a PDF.": "此文件似乎不是 PDF。",
    "This file grew beyond the preview limit. Download it instead.": "文件大小已超过预览上限，请下载后查看。",
    "The CSV could not be parsed.": "无法解析 CSV 文件。",
    "CSV preview is limited to 2 MB.": "CSV 预览仅支持不超过 2 MB 的文件。",
    "CSV must be UTF-8 encoded.": "CSV 文件必须使用 UTF-8 编码。",
    "This type of file is not opened automatically. Use Show in folder or Download instead.":
      "此类文件不会自动打开。请改用「显示所在文件夹」或「下载」。",
    "Preview is available for PDFs and images on macOS.": "此预览功能仅在 macOS 上支持 PDF 和图片。",
    "Open in browser is available for HTML pages.": "只有 HTML 页面可以在浏览器中打开。",
    "Choose a supported editor and a text or code file.": "请选择受支持的编辑器以及文本或代码文件。",
    "The system could not open this file. Check that a suitable application is installed.":
      "系统无法打开此文件，请检查是否安装了合适的应用。",
    "The system could not open this file. Use Download or Copy path instead.":
      "系统无法打开此文件，请改用「下载」或「复制路径」。",
    "This name cannot be passed to the editor on Windows. Use Copy path instead.":
      "Windows 上无法将此名称传给编辑器。请改用「复制路径」。",
    "Windows could not open this folder. Use Copy path instead.": "Windows 无法打开此文件夹。请改用「复制路径」。",
    "Choose a supported editor.": "请选择受支持的编辑器。",
    ["Use a different local development port, not Freehand's own service. "
      + "Example: http://localhost:3000"]: "请使用另一个本地开发端口，不要使用 Freehand 服务的端口。例如：http://localhost:3000",
    "An image of that message is no longer there.": "该消息中的一张图片已不存在。",
    "An image could not be read.": "无法读取图片。",
    "The image is too large to show.": "图片太大，无法显示。",
    // Git validation and checkpoints (not the output of git or a shell).
    "Git does not traverse symbolic links.": "Git 不会沿符号链接访问文件。",
    "Write a commit message.": "请输入提交说明。",
    "Invalid commit ID.": "提交 ID 无效。",
    "Invalid branch.": "分支无效。",
    "Invalid branch name.": "分支名无效。",
    "Invalid base branch.": "基准分支无效。",
    "Invalid worktree.": "工作树无效。",
    "Select at least one file.": "请至少选择一个文件。",
    "Confirm discarding these unstaged changes.": "请确认丢弃这些未暂存的改动。",
    "Confirm the push.": "请确认推送。",
    "Choose a valid remote name.": "请输入有效的远程仓库名称。",
    "Choose a configured remote.": "请选择已配置的远程仓库。",
    "Confirm the remote configuration change.": "请确认远程仓库配置的改动。",
    "Use an HTTPS or user@host:repository Git URL.": "请使用 HTTPS 或 user@host:repository 格式的 Git 地址。",
    "Confirm deleting the merged branch.": "请确认删除已合并的分支。",
    "Confirm the remote operation.": "请确认此远程操作。",
    "Select a worktree.": "请选择一个工作树。",
    "Unknown worktree.": "找不到该工作树。",
    "Cannot remove the current worktree.": "无法移除当前工作树。",
    "Confirm removing the clean worktree.": "请确认移除没有未提交改动的工作树。",
    "Move active conversations to Trash before removing their worktree.": "请先将活跃会话移入废纸篓，再移除它们的工作树。",
    "Switch to a branch before pushing.": "请先切换到某个分支再推送。",
    "Add a remote in the Git panel before pushing.": "请先在 Git 面板添加远程仓库，再推送。",
    "Git's configuration does not name one branch this push would update. Push from a terminal.":
      "Git 配置无法确定本次推送要更新的分支。请在终端中推送。",
    "Install the GitHub CLI (gh), or add a GitHub remote, to open a pull request from here.":
      "请安装 GitHub CLI（gh）或添加 GitHub 远程仓库，再从这里发起 PR。",
    "Commit the worktree's changes first: only commits are merged.": "请先提交工作树中的改动；合并只包含已提交的内容。",
    "The main folder is not on a branch.": "主目录当前未检出任何分支。",
    "The main folder has this branch checked out already.": "主目录已检出此分支。",
    "That is not a checkpoint.": "这不是有效的检查点。",
    "Choose the files to put back.": "请选择要还原的文件。",
    "Nothing to undo in this session.": "此会话中没有可撤销的内容。",
    "There is no checkpoint to put these files back to.": "没有可还原这些文件的检查点。",
    "The files have not changed since this message.": "自这条消息以来，文件没有改动。",
    ["Another conversation is working in this folder. Uncheck ‘Revert file changes’ to undo the conversation only, "
      + "or stop that conversation first."]:
      "另一个会话正在使用此目录。取消勾选「同时回退文件改动」以仅回退对话，或先停止另一个会话。",
    // Settings, connections and tools.
    "Fix the invalid configuration in Service health before starting a conversation.":
      "请先在服务状态页面修复无效配置，再开始会话。",
    "No key was given.": "未提供密钥。",
    "Invalid API key.": "API 密钥无效。",
    "There is no such credential.": "找不到该凭据。",
    "Invalid endpoint URL.": "服务地址无效。",
    "Use an http(s) endpoint without credentials, query parameters or fragments.":
      "请使用不含凭据、查询参数或片段的 HTTP(S) 地址。",
    "Remote endpoints must use HTTPS. HTTP is allowed only on loopback.": "远程服务地址必须使用 HTTPS；仅本机回环地址允许使用 HTTP。",
    "Unknown provider.": "未知的服务商。",
    "Unknown authentication method.": "未知的认证方式。",
    "Invalid model ID.": "模型 ID 无效。",
    "Invalid model options.": "模型选项无效。",
    "No such MCP server.": "找不到该 MCP 服务器。",
    "A server's name is letters, digits, `_`, `.` and `-`.": "服务器名称只能包含字母、数字、`_`、`.` 和 `-`。",
    "Give the command that starts the server, or its http(s) address.": "请输入服务器的启动命令或 HTTP(S) 地址。",
    "Use NAME=VALUE for each entry.": "请将每项写成 NAME=VALUE。",
    "Use letters, numbers, dots, underscores or dashes for the skill name.": "技能名称只能包含字母、数字、点、下划线或连字符。",
    "A linked skill cannot be edited here.": "无法在这里编辑通过链接引用的技能。",
    "Skill text is empty or too large.": "技能内容为空或过长。",
    "This skill exists. Confirm replacement.": "此技能已存在，请确认替换。",
  };
  const servicePatterns = [
    [/^This file is too large to preview \(limit (\d+) MB\)\. Download it or open it with an app instead\.$/,
      "文件太大，无法预览（上限 $1 MB）。请下载或用应用打开。"],
    [/^The (code|cursor|windsurf|zed) command was not found\. Add it to PATH and restart Freehand\.$/,
      "找不到 $1 命令。请将它添加到 PATH 后重启 Freehand。"],
  ];
  function translateService(source) {
    const key = source.trim();
    if (Object.hasOwn(serviceWords, key)) return serviceWords[key];
    for (const [pattern, value] of servicePatterns) if (pattern.test(key)) return key.replace(pattern, value);
    return null;
  }
