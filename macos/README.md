# Freehand 0.1.6 简体中文补丁 · macOS（Apple 芯片）

只支持[指纹匹配](fingerprints.json)的 **macOS arm64** 原版构建，不适用于 Intel Mac、其他版本或其他签名构建。需要 Python 3.9+ 和 macOS 自带工具。可在终端运行 `python3 --version` 检查；如果系统提示安装命令行开发者工具，请先完成安装。

## 安装

1. [下载仓库 ZIP](https://github.com/shu2223/freehand-zh-cn/archive/refs/heads/main.zip) 并完整解压。保留目录结构，不能单独下载 `macos/`，也不要使用 Windows 的发布包。
2. 确认 Freehand 已安装到「应用程序」且你有写入权限。待任务结束后，关闭集成终端，用 **⌘Q** 退出 Freehand。
3. 打开 `macos` 目录，双击 `Install.command`。看到「安装完成」后重新打开 Freehand。若 macOS 不允许双击下载的脚本，请先检查来源和代码；也可在解压后的仓库根目录用下面的 Python 命令执行。无需 `sudo`，不要关闭系统安全检查。
4. 如果之前选择了英文，到 **Settings → Appearance → Language → 简体中文** 切换。菜单会跟随工作台语言。如果工作台仍未更新，等任务结束并关闭集成终端，在「设置 → 关于」重启服务。

## 恢复与命令行

用 **⌘Q** 退出 Freehand 后双击 `Restore.command`，重新打开即可。恢复不会更改语言偏好。也可以在仓库根目录按需运行：

```sh
python3 macos/patch.py status    # 查看状态和备份位置
python3 macos/patch.py install   # 安装
python3 macos/patch.py restore   # 恢复
```

非默认路径可在命令末尾加 `--app "$HOME/Applications/Freehand.app"`。备份按应用路径存放在 `~/Library/Application Support/Freehand-zh-CN/0.1.6-arm64/`。请保留原路径和备份，以便恢复。安装时需要应用和用户目录位于同一磁盘卷，并留有约 1 GB 空间。已有其他补丁或已更新到新版本时，请勿强行覆盖。

## 补丁做了什么

- 离线读取本机安装并验证版本、应用签名、Electron 完整性和 SHA-256 指纹。备份原版后在临时副本构建，不下载或分发 Freehand 本体。
- 复用 Windows 版的翻译，增加 Mac 更新与安装提示。更新 `Info.plist` 中的 ASAR 校验值，保留原应用权限，重新进行本地临时签名（ad hoc），不是开发者签名或 Apple 公证。
- 验证成功后一次性交换应用的 `Contents`，安装后再次校验，失败时换回。不会修改 `~/.freehand` 中的会话、凭据或项目。更新 Freehand 可能会覆盖补丁。

## 开发验证

保留一份指纹匹配的原版，在仓库根目录执行 `python3 tests/verify_mac.py --app /Applications/Freehand.app`。测试只操作临时副本，使用隔离配置检查安装、双语菜单、工作台、Git 面板、服务提示、主题对比度、未知文件保护和恢复，不调用模型。
