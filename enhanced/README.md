# Freehand Exec · 执行增强版

非官方、实验性，面向 **Windows 10/11 x64**。这是可以自行构建的源码补丁，不是独立的 Electron 发行包，也不是让模型调用的 MCP 服务器。只需要界面翻译？请使用 [原有汉化补丁](../README.md)。

## 为什么使用增强版

默认的 `bash` 仍然等待命令完成。增强版允许模型按需启动持久终端，在同一个 Python 解释器、Node REPL、数据库客户端或长任务中继续工作。进程可保留已加载的数据和状态，也可能保留上一步的副作用。模型自行选择，不强制复用。

打开 **设置 → 工具调用分析**，可选最近 24 小时、7 天、30 天、90 天及当前会话范围：

- **核对样本**：区分模型提出、已分派、成功写入、未分派和写入失败。勾选“包含旧记录”可对照日志，查看原生覆盖率与历史补回数。
- **分析行为与重试**：按读取、搜索、修改、测试等行为查看样本集中度、重复命令、异常后重试和后续耗时。后续正常退出不等于任务成功。
- **查看复用机会**：哪些程序在同一会话反复启动？是否重复生成了很多初始化命令？哪些进程实际收到了多次输入？
- **检查等待开销**：对比等待上限、空轮询率、最长连续空轮询、进程寿命、Ctrl+C 和超时。
- **分析模型输出**：按回复去重。只在整批工具调用能明确归到同一程序或进程时，才将该回复的用量算给它。纯空轮询 Token 是值得检查的开销，**不是保证可节省的数量**。
- **导出汇总**：保存本机 JSON，不含逐进程明细。普通命令、交互输入、轮询和关闭操作分别统计。

详见 [工具参数、资源限制与统计口径](overlay/docs/persistent-exec.zh-CN.md)。

## Windows 安装

1. 安装 Freehand Desktop **0.1.6 x64**（默认用户安装目录 `%LOCALAPPDATA%\Programs\freehand-desktop`）、[Git for Windows](https://gitforwindows.org/) 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。不需要管理员权限。安装需要联网下载指定的 FreeHand 源码、Python 3.11 和依赖。
2. [下载本仓库完整 ZIP](https://github.com/shu2223/freehand-zh-cn/archive/refs/heads/main.zip) 并全部解压，或克隆仓库。不要只复制 `enhanced`，它也使用 `source` 中的汉化资源。旧的 `freehand-zh-CN-0.1.6-win-x64.zip` 仅提供汉化。
3. 等运行中的任务结束，关闭桌面窗口，双击 **`enhanced\Install.cmd`**。它在 `%LOCALAPPDATA%\Freehand-Exec\app` 创建独立运行环境，不覆盖已有目录。工作台默认中文；原生桌面菜单沿用已安装的桌面程序，需要时可另装纯汉化补丁。
4. 安装后会询问是否备份并切换图标。选 `Y` 将匹配的当前用户桌面、开始菜单快捷方式指向增强版；选 `N` 保持不变。没有匹配图标时不会替换其他入口。可随时双击 `%LOCALAPPDATA%\Freehand-Exec\app\start-desktop.cmd` 启动。
5. 首次使用请在增强版内自行登录。**不要复制原版凭据**。原版直接从安装目录 `Freehand.exe` 启动，仍使用原有数据目录。

增强版不替换安装目录的程序，不注册开机自启，不改变系统环境变量。不要在正在执行任务时移动安装目录。此安装方法只面向 Windows；原仓库的 macOS 纯汉化流程不受影响。

### 开关和命令行

首次创建 `%USERPROFILE%\.freehand-exec\config.json` 时启用 `persistent_exec`，工具指标默认跟随它。已存在的配置不会被改动。如需自行启用，在这个文件中**合并**以下字段，不要覆盖其他设置，然后新建会话：

```json
{
  "persistent_exec": true,
  "tool_metrics": true
}
```

`tool_metrics` 设为 `false` 可单独关闭新指标。已有会话沿用各自配置。普通 `freehand` 命令不会被全局替换。PowerShell 示例：

```powershell
$cli = "$env:LOCALAPPDATA\Freehand-Exec\app\start-freehand.cmd"
& $cli stats --tools --days 7 --by-model
& $cli stats --tools --days 30 --json
& $cli web
```

### 隐私和执行边界

- 指标写入 `.freehand-exec\trace\<会话ID>` 下的 `tools.jsonl`、`terminal-exits.jsonl` 和 `tool-batches.jsonl`。
  只保留预设分类、调用位置、长度、状态、耗时、用量和计数等。重复命令在内存比对，不写入命令、命令摘要、终端内容或原始进程 ID。
  分析页不会自动提交统计或调用模型。正常对话仍由你配置的模型服务处理。
- **仅手动勾选**“包含旧记录”时，分析页才额外读取旧会话的本机事件日志等信息。结果在内存合并，不补写旧日志。原有日志、追踪和输出文件仍可能包含敏感内容，请勿发布整个配置或会话目录。分享汇总前也请检查模型名称和活动日期。
- 终端以本机用户权限运行，并非沙箱。后台进程可能继续读写文件。重要操作完成后及时关闭终端，勿向模型或终端输入凭据。不同会话不共用终端句柄，但不隔离同一用户的文件和端口。

### 还原与升级

1. 等任务结束后关闭增强版，先双击 `enhanced\Restore.cmd`。仅还原由本安装管理的快捷方式，不删除会话或配置。备份在 `%USERPROFILE%\.freehand-exec\shortcut-backups`。若安装目录已被移走，可手动将备份中的 `.lnk` 复制回桌面或开始菜单。
2. 如需卸载，等增强版后台服务退出后，确认无需保留工作树中的个人修改，再移走 `%LOCALAPPDATA%\Freehand-Exec\app`。升级也请先还原快捷方式并移走旧目录，再重新安装。原有独立配置继续保留。
3. 纯汉化是另一套补丁；若也要还原它，请使用 [纯汉化还原说明](../freehand-zh-CN-0.1.6/README.md)。

## 构建与测试

基线是 [microsoft/FreeHand `e8dfbed8698628f766c4ee719cbe7df94e4cf20e`](https://github.com/microsoft/FreeHand/commit/e8dfbed8698628f766c4ee719cbe7df94e4cf20e)，**不是** `v0.1.6` 标签。`prepare.py` 在新目录中获取这个提交，校验并应用 `freehand-exec.patch`，复制 `overlay/` 新模块及测试，再使用 [原有构建脚本](../source/build.py) 生成中文 Web 资源。它不改写原安装的 ASAR。安装模式还会使用上游 `uv.lock` 构建独立 Python 环境。

仓库根目录下运行以下命令。测试使用临时目录和模拟服务，不调用真实模型。`--runtime` 需要 Windows、Python 3.11、Git、Node.js 和 uv。准备源码和检查脚本还可传 `--source <本地上游 Git 目录>`，须包含指定提交。

```powershell
python -I tests/verify_enhanced.py --runtime
python -I enhanced/prepare.py ..\FreeHand-exec-dev
cd ..\FreeHand-exec-dev
uv sync --frozen --extra dev --python 3.11
$env:PYTHONUTF8 = "1"
uv run --no-sync pytest -q tests/test_persistent_exec.py tests/test_tool_metrics.py tests/test_toolstats.py tests/test_desktop_launcher.py
$env:FREEHAND_CHROME = "C:\Program Files\Google\Chrome\Application\chrome.exe"
uv run --no-sync pytest -q tests/test_web_toolstats.py --require-browser
```

不带 `--install` 的 `prepare.py` 仅生成开发源码，不创建用户配置、修改快捷方式或安装依赖。补丁遵循 [MIT](../LICENSE)，保留上游版权及[第三方声明](../freehand-zh-CN-0.1.6/THIRD_PARTY_NOTICES.md)。
