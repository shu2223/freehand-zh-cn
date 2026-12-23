"""Build the patch from a matching Freehand 0.1.6 Windows x64 installation."""
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import struct

SRC = Path(__file__).resolve().parent
WEB = 'resources/freehand/_internal/freehand/web/'
ASAR = 'resources/app.asar'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected one original fragment: {old[:100]}')
    return text.replace(old, new, 1)


def read_asar(raw):
    header_size, = struct.unpack_from('<I', raw, 4)
    json_size, = struct.unpack_from('<I', raw, 12)
    return json.loads(raw[16:16 + json_size]), raw[8 + header_size:]


def entries(tree, parent=''):
    for name, item in tree['files'].items():
        key = parent + name
        if 'files' in item:
            yield from entries(item, key + '/')
        elif 'offset' in item:
            yield key, item


def contents(item, data):
    offset = int(item['offset'])
    return data[offset:offset + item['size']]


def pack(header, data, changes):
    header = deepcopy(header)
    for name in changes:
        header['files'].setdefault(name, {'size': 0, 'offset': '0', 'integrity': {}})
    payload = bytearray()
    for name, item in entries(header):
        blob = changes[name] if name in changes else contents(item, data)
        if name in changes:
            block = item.get('integrity', {}).get('blockSize', 4194304)
            item.update(size=len(blob), integrity={'algorithm': 'SHA256', 'hash': sha(blob), 'blockSize': block,
                        'blocks': [sha(blob[i:i + block]) for i in range(0, len(blob), block)] or [sha(b'')]})
        item['offset'] = str(len(payload))
        payload.extend(blob)
    raw = json.dumps(header, separators=(',', ':'), ensure_ascii=False).encode()
    padded = raw + b'\0' * (-len(raw) % 4)
    return struct.pack('<IIII', 4, len(padded) + 8, len(padded) + 4, len(raw)) + padded + payload


def desktop(raw, *, mac=False):
    header, data = read_asar(raw)
    original = {k: contents(item, data) for k, item in entries(header)}
    if json.loads(original['package.json'])['version'] != '0.1.6':
        raise ValueError('Expected Freehand 0.1.6')
    main = original['main.js'].decode()
    main = replace(main, 'function buildMenu() {', '''const desktopWords = require("./desktop-zh.cjs");
let nativeLanguage;
const ui = (text) => (nativeLanguage ?? readState().locale ?? "zh") === "zh" ? desktopWords.translate(text) : text;
const roleLabels = { about: "About Freehand", hide: "Hide Freehand", hideOthers: "Hide Others", unhide: "Show All",
  quit: "Quit", undo: "Undo", redo: "Redo", cut: "Cut", copy: "Copy", paste: "Paste", selectAll: "Select All",
  reload: "Reload", toggleDevTools: "Toggle Developer Tools", resetZoom: "Actual Size", zoomIn: "Zoom In",
  zoomOut: "Zoom Out", togglefullscreen: "Toggle Full Screen", minimize: "Minimize", close: "Close" };
function localizedMenu(items) {
  return items.map((item) => {
    const label = item.label ?? (item.role ? roleLabels[item.role] : undefined);
    if (label && ui(label) !== label) item.label = ui(label);
    if (item.submenu) item.submenu = localizedMenu(item.submenu);
    return item;
  });
}

function buildMenu() {''')
    main = replace(main, 'Menu.buildFromTemplate([', 'Menu.buildFromTemplate(localizedMenu([')
    main = replace(main, '{ role: "windowMenu" },', '''{ role: "windowMenu", label: ui("Window"),
      ...(process.platform === "win32" && ui("Window") !== "Window" ?
        { submenu: [{ role: "minimize" }, { role: "close" }] } : {}) },''')
    main = replace(main, '  ]));\n}', '  ])));\n}')
    main = replace(main, 'ipcMain.handle("set-shortcuts",', '''ipcMain.handle("set-ui-language", (event, language) => {
  assertTrusted(event);
  if (event.senderFrame !== event.sender.mainFrame || !["en", "zh"].includes(language)) return;
  if (language === nativeLanguage) return;
  nativeLanguage = language;
  remember({ locale: language });
  buildMenu();
});

ipcMain.handle("set-shortcuts",''')
    for text in ['The bundled CLI is missing. Reinstall Freehand, or choose an existing CLI for development.',
                 'Freehand recovery', 'The local service could not start', 'Choose the freehand executable',
                 'Development installation', 'Updates are available in installed releases, not development builds.']:
        main = replace(main, f'"{text}"', f'ui("{text}")')
    main = replace(main, r'error + "\n\nConversations and credentials were not removed."',
                   r'error + "\n\n" + ui("Conversations and credentials were not removed.")')
    main = replace(main, '["Retry", "Choose CLI…", "Open data folder", "Installation help", "Quit"], defaultId',
                   '["Retry", "Choose CLI…", "Open data folder", "Installation help", "Quit"].map(ui), defaultId')
    help_text = ('Released builds include the CLI. For a source checkout, install it with:' if mac
                 else 'To install from a source checkout, run:')
    main = replace(main, rf'"{help_text}\n\n" + INSTALL', rf'ui("{help_text}") + "\n\n" + INSTALL')
    main = replace(main, 'showDialog: (options) => dialog.showMessageBox(win, options), openExternal:',
                   '''showDialog: (options) => dialog.showMessageBox(win, { ...options,
        message: ui(options.message), detail: options.detail?.split("\\n").map(ui).join("\\n"),
        buttons: options.buttons?.map(ui) }), openExternal:''')
    main = replace(main, '  return installedUpdates();',
                   '  const result = await installedUpdates();\n  return { ...result, message: ui(result.message) };')
    preload = replace(original['preload.js'].decode(), '  platform: process.platform,',
                      '  platform: process.platform,\n  setUILanguage: (language) => ipcRenderer.invoke("set-ui-language", language),')
    words = (SRC / 'desktop-zh.cjs').read_text(encoding='utf-8')
    if mac:
        extra = (SRC / 'desktop-mac-words.js').read_text(encoding='utf-8')
        words = replace(words, 'const words = {\n', 'const words = {\n' + extra)
    return pack(header, data, {'main.js': main.encode(), 'preload.js': preload.encode(),
                               'desktop-zh.cjs': words.encode()})


def workbench(text):
    text = replace(text, '  const prefs = recall("freehand.appearance", { language: "en", font: "system", size: 14, density: "comfortable" });',
                   '''  const prefs = { language: "zh", font: "system", size: 14, density: "comfortable",
    ...recall("freehand.appearance", {}) };
  if (prefs.language !== "en") prefs.language = "zh";''')
    text = replace(text, '    input.placeholder = tr("Ask anything, or describe a task", "问个问题，或描述你想完成的任务");\n', '')
    text = replace(text, 'prefs.language, (v) => change("language", v));',
                   '''prefs.language, (v) => {
        change("language", v);
        panels.appearance(body);
        body.querySelector('select[aria-label="Language"]')?.focus();
      });''')
    text = replace(text, '    window.freehandLanguage?.(prefs.language);',
                   '    window.freehandLanguage?.(prefs.language);\n    desktop?.setUILanguage?.(prefs.language).catch(() => {});')
    first = text.index('    async git(body, sid) {')
    last = text.index('    async preview(body, sid) {', first)
    text = text[:first] + (SRC / 'web-git.js').read_text(encoding='utf-8') + text[last:]
    return text


def app(text):
    text = replace(text, '  title.append(lettering);', '  title.append(lettering, el("span", "welcome-zh", "让模型放手去做！"));')
    text = replace(text, '  node.append(el("span", "toast-message", cap(text)));',
                   '  node.append(el("span", mark === "raw" ? "toast-message raw" : "toast-message", '
                   'mark === "raw" ? text : cap(text)));')
    text = replace(text, 'function confirmDialog(title, text, action, { danger = false, extra = null } = {}) {',
                   'function confirmDialog(title, text, action, { danger = false, extra = null, rawText = false } = {}) {')
    text = replace(text, '    box.append(el("h2", "", title), el("p", "", text));\n    if (extra)',
                   '    box.append(el("h2", "", title), el("p", rawText ? "raw" : "", text));\n    if (extra)')
    return text


def config(*, mac=False):
    observer = (SRC / 'web-observer.js').read_text(encoding='utf-8')
    if mac:
        # Preserve the extra translation roots in the Mac build's original i18n.js.
        observer = replace(observer, '#drawer,dialog,.pop', '#drawer,#dialog,dialog,#notice,#latest,.pop')
    return {
        ASAR: lambda raw: desktop(raw, mac=mac),
        WEB + 'i18n.js': lambda raw: (raw.decode().split('  const originals = new WeakMap();', 1)[0]
                                      + (SRC / 'web-words.js').read_text(encoding='utf-8')
                                      + (SRC / 'web-service-words.js').read_text(encoding='utf-8')
                                      + observer).encode(),
        WEB + 'workbench.js': lambda raw: workbench(raw.decode()).encode(),
        WEB + 'app.js': lambda raw: app(raw.decode()).encode(),
        WEB + 'app.css': lambda raw: raw + b'\n' + (SRC / 'web-theme.css').read_bytes(),
        WEB + 'welcome-motion.js': lambda raw: replace(raw.decode(),
            'const brand = box.querySelector(".welcome-brand"), tagline = box.querySelector(".welcome-tagline");',
            'const brand = box.querySelector(".welcome-brand");\n    const tagline = root.lang === "zh-CN" ? null : box.querySelector(".welcome-tagline");').encode(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    local = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local'))
    parser.add_argument('--install', type=Path, default=local / 'Programs/freehand-desktop')
    parser.add_argument('--out', type=Path, default=SRC.parent / 'freehand-zh-CN-0.1.6')
    args = parser.parse_args()
    known = json.loads((SRC / 'originals.json').read_bytes())
    previous = json.loads((SRC / 'previous.json').read_bytes())
    manifest = {'version': '0.1.6', 'files': []}
    payload = args.out / 'payload'
    payload.mkdir(parents=True, exist_ok=True)
    for index, (rel, patch) in enumerate(config().items()):
        before = (args.install / rel).read_bytes()
        if sha(before) != known[rel]:
            raise ValueError(f'Unexpected installed build: {rel}')
        after = patch(before)
        name = f'{index}.bin'
        (payload / name).write_bytes(after)
        manifest['files'].append({'path': rel, 'payload': name, 'original': sha(before),
                                  'localized': sha(after), 'previous': previous.get(rel, [])})
    (args.out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
