// Only Freehand's labels and dialog text; leave error details, paths and release metadata intact.
const words = {
  "File": "文件", "Edit": "编辑", "View": "视图", "Window": "窗口", "Help": "帮助",
  "Settings…": "设置…", "New Session": "新建会话", "Open Folder…": "打开文件夹…",
  "Go Anywhere…": "快速跳转…", "Find…": "查找…", "Find Next": "查找下一处", "Find Previous": "查找上一处",
  "Files": "文件", "Terminal": "终端", "Inbox": "活动", "Service Health": "服务状态",
  "Toggle Sidebar": "切换侧栏", "Service Health & Recovery": "服务状态与恢复", "Check for Updates…": "检查更新…",
  "About Freehand": "关于 Freehand", "Hide Freehand": "隐藏 Freehand", "Hide Others": "隐藏其他窗口",
  "Show All": "显示全部", "Quit": "退出", "Undo": "撤销", "Redo": "重做", "Cut": "剪切", "Copy": "复制",
  "Paste": "粘贴", "Select All": "全选", "Reload": "重新加载", "Toggle Developer Tools": "切换开发者工具",
  "Actual Size": "实际大小", "Zoom In": "放大", "Zoom Out": "缩小", "Toggle Full Screen": "切换全屏",
  "Minimize": "最小化", "Close": "关闭",
  "Freehand recovery": "Freehand 恢复", "The local service could not start": "无法启动本地服务",
  "Conversations and credentials were not removed.": "会话和凭据未被删除。", "Retry": "重试",
  "Choose CLI…": "选择 CLI…", "Open data folder": "打开数据文件夹", "Installation help": "安装帮助",
  "Choose the freehand executable": "选择 Freehand 可执行文件", "Development installation": "开发版安装",
  "To install from a source checkout, run:": "要从源码安装，请运行：",
  "The bundled CLI is missing. Reinstall Freehand, or choose an existing CLI for development.":
    "找不到随附的 CLI。请重新安装 Freehand，或选择一个已有的 CLI 用于开发。",
  "Updates are available in installed releases, not development builds.": "开发版不支持检查更新，请使用正式安装包。",
  "Windows updates require manual installation.": "Windows 版需要手动安装更新。",
  "Download the installer for this computer, then install it manually.": "请下载适用于这台电脑的安装包，然后手动安装。",
  "No matching installer was found. Open the release page to review supported platforms.":
    "没有找到匹配的安装包。请打开发行页面查看受支持的平台。",
  "Open installer download": "打开安装包下载链接", "Open release page": "打开发行页面", "Later": "稍后",
  "Update postponed.": "已推迟更新。",
  "Opened the official download. Finish tasks and close Freehand before replacing the app.":
    "已打开官方下载页面。请先完成任务并退出 Freehand，再安装新版。",
  "No matching Windows installer is available. Update local builds from source.":
    "没有匹配的 Windows 安装包。如果使用本地构建版，请从源码更新。",
  "Update check failed. Check your connection and try again; no update was installed.":
    "检查更新失败。请检查网络后重试；未安装更新。",
};
function translate(text) {
  if (typeof text !== "string") return text;
  if (Object.hasOwn(words, text)) return words[text];
  let found = /^Freehand (\S+) is available$/.exec(text);
  if (found) return `Freehand ${found[1]} 已发布`;
  found = /^You're up to date on the (preview|stable) channel\.$/.exec(text);
  if (found) return `已是${found[1] === "preview" ? "预览" : "稳定"}渠道的最新版本。`;
  return text;
}
module.exports = { translate };
