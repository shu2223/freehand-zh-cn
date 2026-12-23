"""Verify install, rollback and language switching on a disposable Windows install copy."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source.build import ASAR, contents, pack, read_asar, replace, sha

PATCH = ROOT / 'freehand-zh-CN-0.1.6'

RENDERER_CHECK = r'''
(async () => {
  const wait = () => new Promise(resolve => setTimeout(resolve, 100));
  const check = (condition, message) => { if (!condition) throw new Error(message); };
  const get = (selector) => document.querySelector(selector);
  const until = async (ready) => {
    for (let i = 0; i < 40 && !ready(); i++) await wait();
    return ready();
  };
  check(document.documentElement.lang === 'zh-CN', 'default language');
  check(get('#new span').textContent === '新建会话', 'new conversation button');
  check(get('#input').getAttribute('aria-label') === '发给模型的消息', 'composer accessibility');
  const toggle = document.createElement('button');
  get('#side').append(toggle);
  toggle.title = 'Settings';
  const loose = document.createElement('span');
  loose.className = 'queue-preview';
  loose.textContent = 'Settings';
  get('#dock').append(loose);
  const message = document.createElement('div');
  message.className = 'you';
  message.textContent = 'Settings';
  get('#log').append(message);
  check(await until(() => toggle.title === '设置'), `dynamic tooltip translated: ${toggle.title} (${toggle.isConnected})`);
  check(loose.textContent === 'Settings' && message.textContent === 'Settings', 'original message preserved');
  toggle.removeAttribute('title');
  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  check(!toggle.hasAttribute('title'), 'removed tooltip must stay removed');
  window.freehandWorkbench.open('appearance');
  let select;
  for (let i = 0; i < 35 && !select; i++) {
    await wait();
    select = get('select[aria-label="语言"]');
  }
  check(select?.value === 'zh', 'Chinese appearance settings');
  const previousTheme = document.documentElement.getAttribute('data-theme');
  const mockList = document.createElement('select');
  const group = document.createElement('optgroup');
  group.label = 'Models';
  const option = new Option('Model A', 'a');
  group.append(option);
  mockList.append(group);
  select.after(mockList);
  const luminance = (cssColor) => {
    const rgb = cssColor.match(/[\d.]+/g).slice(0, 3).map(x => {
      const c = Number(x) / 255;
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
  };
  for (const theme of ['dark', 'light']) {
    document.documentElement.dataset.theme = theme;
    for (const node of [select.options[0], group, option]) {
      const style = getComputedStyle(node);
      check(/^rgb\(/.test(style.backgroundColor), `${theme} option background must be opaque`);
      const fg = luminance(style.color), bg = luminance(style.backgroundColor);
      check((Math.max(fg, bg) + 0.05) / (Math.min(fg, bg) + 0.05) >= 4.5, `${theme} option contrast`);
      check(theme === 'dark' ? fg > bg : fg < bg, `${theme} option colors follow the theme`);
    }
  }
  mockList.remove();
  if (previousTheme === null) document.documentElement.removeAttribute('data-theme');
  else document.documentElement.setAttribute('data-theme', previousTheme);

  select.value = 'en';
  select.dispatchEvent(new Event('change', {bubbles: true}));
  await wait();
  check(document.documentElement.lang === 'en', 'English language');
  check(get('#new span').textContent === 'New conversation', 'English button restored');
  check(get('#input').getAttribute('aria-label') === 'Message to the model', 'English accessibility restored');
  check(loose.textContent === 'Settings' && message.textContent === 'Settings', 'original content unchanged');
  return true;
})()
'''


def patch(action, install, expected=0, bundle=PATCH):
    result = subprocess.run(['powershell.exe', '-NoProfile', '-File', bundle / 'Patch.ps1',
                             '-Action', action, '-InstallDir', install], capture_output=True, timeout=30)
    for text in (result.stdout, result.stderr):
        if text:
            print(text.decode('utf-8', 'replace').strip())
    assert result.returncode == expected, (action, result.returncode, expected)


def smoke(install, suffix):
    result = subprocess.run([install / 'Freehand.exe'], env={**os.environ, 'FREEHAND_DESKTOP_SMOKE': '1'},
                            capture_output=True, timeout=55)
    out = result.stdout.decode('utf-8', 'replace')
    print(out.strip())
    if result.stderr:
        print(result.stderr.decode('utf-8', 'replace').strip())
    assert result.returncode == 0 and suffix in out, (result.returncode, out)


def test(install, previous_bundle=None):
    manifest = json.loads((PATCH / 'manifest.json').read_bytes())
    files = manifest['files']
    for f in files:
        assert sha((install / f['path']).read_bytes()) == f['original']
        assert sha((PATCH / 'payload' / f['payload']).read_bytes()) == f['localized']
    old = (install / ASAR).read_bytes()
    original_header, original_data = read_asar(old)
    patch('Install', install)
    patch('Install', install)
    patch('Status', install)
    for f in files:
        assert sha((install / f['path']).read_bytes()) == f['localized']
    localized = (install / ASAR).read_bytes()
    header, data = read_asar(localized)
    assert contents(original_header['files']['package.json'], original_data) == contents(header['files']['package.json'], data)
    smoke(install, '"signedIn":true')
    # Add assertions only to the temporary build. Smoke mode starts with a clean profile and no model credentials.
    main = contents(header['files']['main.js'], data).decode()
    instrumented = replace(main, '        const frame = await smokeFrame(win.webContents);',
        '''        if (Menu.getApplicationMenu().items[0]?.label !== "文件") throw new Error("Chinese native menu");
        await win.webContents.executeJavaScript(''' + json.dumps(RENDERER_CHECK) + ''');
        if (Menu.getApplicationMenu().items[0]?.label !== "File") throw new Error("English native menu");
        console.log("Dropdown contrast, language switch and original content verified");
        const frame = await smokeFrame(win.webContents);''')
    instrumented = replace(instrumented, 'console.error("The desktop smoke check could not capture a rendered page.");',
                           'console.error(error.message);')
    try:
        (install / ASAR).write_bytes(pack(header, data, {'main.js': instrumented.encode()}))
        smoke(install, 'Dropdown contrast, language switch and original content verified')
    finally:
        (install / ASAR).write_bytes(localized)
    unusual = install / files[-1]['path']
    patched = unusual.read_bytes()
    unusual.write_bytes(patched + b'\n// third-party edit\n')
    try:
        patch('Restore', install, expected=1)
        assert (install / ASAR).read_bytes() == localized
    finally:
        unusual.write_bytes(patched)
    patch('Restore', install)
    patch('Restore', install)
    patch('Status', install)
    for f in files:
        assert sha((install / f['path']).read_bytes()) == f['original']
    if previous_bundle:
        patch('Install', install, bundle=previous_bundle)
        patch('Status', install)
        patch('Restore', install)
        for f in files:
            assert sha((install / f['path']).read_bytes()) == f['original']
        patch('Install', install, bundle=previous_bundle)
        patch('Install', install)
        for f in files:
            assert sha((install / f['path']).read_bytes()) == f['localized']
        patch('Restore', install)
        for f in files:
            assert sha((install / f['path']).read_bytes()) == f['original']
        print('Upgrade from previous release and original restore verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-dir', type=Path, default=Path(os.environ['LOCALAPPDATA']) / 'Programs/freehand-desktop')
    parser.add_argument('--previous-bundle', type=Path, help='optional path to unpacked previous patch')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='freehand-zh-verify-', ignore_cleanup_errors=True) as tmp:
        test(shutil.copytree(args.original_dir, Path(tmp) / 'Freehand'), args.previous_bundle)
