# Freehand 简体中文补丁 · 0.1.6（Windows x64）

这是针对特定 Windows x64 构建的非官方补丁。沿用 Freehand 自带的语言选项，汉化桌面菜单、常见更新与恢复提示，并补齐工作台的欢迎页、工具提示和部分辅助功能标签。包含深色主题下拉选项配色修复，并补译 Git 面板的标签、状态与操作确认。会话删除、终端限制、工作区和文件预览的常见错误提示也已补译。Git 输出、分支与远程仓库名称、提交说明和路径保持原样。不翻译模型回复、输入内容、代码或终端输出。不联网安装，不需要管理员权限，不修改 `.freehand` 中的会话、凭据或项目文件。

## 安装

1. 将压缩包完整解压，不要直接在压缩包内运行脚本。
2. 保存工作并退出 Freehand 桌面版（**文件 → 退出** 或 **File → Quit**）。
3. 双击 `Install.cmd`。看到 `Install complete` 后重新打开 Freehand。
4. 未设置语言时默认用简体中文；如果你之前明确选择了英文，到 **Settings → Appearance → Language → 简体中文** 切换。桌面菜单会跟随工作台的语言设置。

Freehand 的后台服务可能仍在运行，旧的网页资源也会留在内存中。若重新打开后工作台仍显示旧界面，等任务完成并关闭集成终端后，从 **设置 → 关于 → 重启服务…**（或 **Settings → About → Restart service…**）重启；仅刷新窗口不够。也可以退出 Freehand，等待后台服务空闲退出后再打开。

已安装前几版补丁时，直接用新版的 `Install.cmd` 即可升级，不必先恢复。

## 恢复原版

退出 Freehand，双击同一目录的 `Restore.cmd`，然后重新打开；若后台服务未退出，同样需要重启服务。恢复仅还原程序资源，不会重置你手动选择的语言。你可以在外观设置中切回 `English`。

## 安装路径与兼容性

- 默认安装路径：`%LOCALAPPDATA%\Programs\freehand-desktop`。非默认路径可在命令提示符中运行：`Install.cmd -InstallDir "D:\Apps\Freehand"`，恢复时把 `Install.cmd` 换成 `Restore.cmd`。
- 可运行 `powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\Patch.ps1 -Action Status` 查看补丁状态。
- 脚本校验当前资源版本，自动备份被替换的原件到安装目录下的 `resources\freehand-zh-backup-0.1.6`，并拒绝覆盖不匹配的其他构建。请保留解压后的补丁和原件备份以便恢复。Freehand 更新后请勿套用旧补丁。
- 如果 Windows PowerShell 阻止来自下载的脚本，只在确认文件来源可信后，右键 ZIP → **属性 → 解除锁定**，然后重新解压；脚本不会修改系统执行策略。

上游项目：[microsoft/FreeHand](https://github.com/microsoft/FreeHand)，原项目许可见 `LICENSE` 和 `THIRD_PARTY_NOTICES.md`。
