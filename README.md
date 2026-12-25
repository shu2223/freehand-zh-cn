# Freehand 简体中文补丁与执行增强版

这是一个非官方的 Freehand 补丁仓库。**只想使用中文界面，不需要安装增强版。** 两种方案可以独立选择：

| 我需要 | 平台 | 获取方式 |
| --- | --- | --- |
| 简体中文界面，保留原来的执行能力 | Windows x64 | [汉化版 Release](https://github.com/shu2223/freehand-zh-cn/releases/latest) · [安装与还原](freehand-zh-CN-0.1.6/README.md) |
| 简体中文界面 | macOS Apple 芯片 | [Mac 安装指南](macos/README.md) |
| 中文工作台 + 持久终端 + 本机工具调用分析 | Windows x64（实验性） | [增强版安装指南](enhanced/README.md) · [完整源码 ZIP](https://github.com/shu2223/freehand-zh-cn/archive/refs/heads/main.zip) |

## 执行增强版 · Freehand Exec

- **持续操作同一进程**：`bash` 可提前返回，模型通过 `interact` 发送输入、读取新增输出、等待或关闭终端。
- **观察重复开销**：在「设置 → 工具调用分析」查看同类程序重复启动、同一终端多次输入、空轮询、超时和模型输出 Token。
- **独立配置**：复用已安装的桌面窗口，使用单独的运行时和 `~/.freehand-exec`。可选接管当前用户的 Freehand 图标，可恢复。

增强版按固定的上游源码提交在本机构建。需要 Git for Windows 和 uv；完整解压后运行 `enhanced\Install.cmd`。
**旧的纯汉化 Release 压缩包不含增强版。** 增强版不会自动合并进程，统计也不代表必然节省 Token。
请先阅读 [安装要求、隐私与卸载](enhanced/README.md)。

## 纯汉化补丁

适用于 **Freehand 0.1.6（Windows x64 / macOS Apple 芯片，仅限已验证的构建）** 的非官方汉化补丁。它补齐了桌面菜单、欢迎页、常见更新与恢复提示，以及工作台部分遗漏的翻译。桌面菜单会跟随「设置 → 外观 → 语言」切换。会话内容、模型回复、代码和终端输出不会被翻译。包括深色主题下的下拉选项对比度修复，以及 Git 面板、会话删除、终端限制、工作区和文件预览的提示补译。

## 纯汉化下载、安装与恢复

### macOS · Apple 芯片（arm64）

1. [下载 Mac 补丁源码 ZIP](https://github.com/shu2223/freehand-zh-cn/archive/refs/heads/main.zip)，完整解压。需要 Python 3.9+，不要单独下载 `macos` 文件夹。
2. 用 **⌘Q** 退出 Freehand，双击 `macos/Install.command`，完成后重新打开。如需恢复，退出后双击 `macos/Restore.command`。
3. Mac 版在本机备份原版、生成补丁并重新进行本地临时签名。命令行用法、备份位置和限制见 [Mac 安装指南](macos/README.md)。

### Windows · x64

1. 从 [Releases](https://github.com/shu2223/freehand-zh-cn/releases/latest) 下载 `freehand-zh-CN-0.1.6-win-x64.zip`，完整解压。不要下载旁边 GitHub 自动生成的 `Source code` 压缩包来安装。
2. 退出 Freehand，双击 `Install.cmd`，成功后重新打开。已安装前几版补丁可直接升级。未设置过语言时默认使用简体中文；已选择英文的用户可以到 **Settings → Appearance → Language → 简体中文** 切换。
3. 如需恢复原版，退出 Freehand，双击 `Restore.cmd` 后重新打开。

如果桌面菜单已变化而工作台仍是原样，请等任务结束并关闭集成终端，再到「设置 → 关于」重启本地服务。更多说明见 [Windows 安装指南](freehand-zh-CN-0.1.6/README.md)。

**纯汉化兼容性：** 同为 `0.1.6` 的不同构建也可能不兼容。补丁会检查 SHA-256 文件指纹（[Windows](source/originals.json) / [macOS](macos/fingerprints.json)），备份原件，并拒绝覆盖未知构建。不提供 Freehand 本体或安装器；不支持 Intel Mac、Linux 或其他版本。补丁不修改 `.freehand` 下的会话、凭据或项目文件。

## 维护与贡献

- `enhanced/`：增强版源码差异、新模块、独立安装及还原入口。见 [增强版构建与测试](enhanced/README.md#构建与测试)。

- `source/desktop-zh.cjs`：桌面词条；`source/web-words.js` 和 `source/web-observer.js`：网页补译和语言切换逻辑；`source/web-theme.css`：样式修复；`source/web-git.js`：Git 面板补译；`source/web-service-words.js`：仅用于提示区域的 Freehand 应用错误词条。
- `source/build.py`：从已验证的原版安装生成资源和校验清单；`source/package.py`：生成 Release 压缩包及校验值。
- `freehand-zh-CN-0.1.6/`：Windows 安装、恢复脚本和用户说明。构建产物不提交到 Git。
- `macos/patch.py`、`source/desktop-mac-words.js`：Mac 安装器和专用词条。使用 `python3 tests/verify_mac.py` 在 Mac 上验证，详见 [Mac 安装指南](macos/README.md)。

在 Windows 上使用 Python 3.10+，保留一份未修改且指纹匹配的 Freehand 安装，然后在仓库根目录运行：

```powershell
python source/build.py
python tests/verify.py
python source/package.py
```

非默认安装位置可为构建脚本传入 `--install "D:\Apps\Freehand"`、为测试脚本传入 `--original-dir "D:\Apps\Freehand"`。测试会复制程序并使用隔离的临时配置，校验下拉选项在浅色和深色主题中的对比度、安装、双语切换、已知提示和原始错误的区分、未知构建保护和原样回滚，不调用模型服务。

欢迎通过 [Issues](https://github.com/shu2223/freehand-zh-cn/issues) 提交漏译或兼容问题。请注明 Freehand 版本、界面位置和原文，不要附上凭据、会话或未脱敏的日志。适配新版本时，请重新核对界面、资源指纹和恢复流程，而不是跳过校验。

## 许可

本补丁采用 [MIT 许可证](LICENSE)。保留 [microsoft/FreeHand](https://github.com/microsoft/FreeHand) 的版权及[第三方声明](freehand-zh-CN-0.1.6/THIRD_PARTY_NOTICES.md)。本项目与 Microsoft 无隶属或背书关系。
