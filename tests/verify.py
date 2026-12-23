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

  const gitTranslations = async (zh) => {
    const t = (en, cn) => zh ? cn : en;
    const host = document.createElement('div');
    get('#side').append(host);
    const originalFetch = window.fetch;
    let gitWrites = 0;
    window.fetch = (url, options) => {
      const route = new URL(url, location.href).pathname;
      if (!/^\/api\/workbench\/git(?:-diff|-commit)?$/.test(route)) return originalFetch(url, options);
      if (options?.method && options.method !== 'GET') {
        gitWrites++;
        return Promise.resolve(Response.json({error: 'Test never writes Git state'}, {status: 400}));
      }
      if (route.endsWith('/git-diff')) return Promise.resolve(Response.json({patch: '', cut: false}));
      if (route.endsWith('/git-commit')) return Promise.resolve(Response.json({patch: 'Settings', cut: true}));
      return Promise.resolve(Response.json({root: '/tmp/mock', branch: 'Changes', branches: ['Changes', 'topic'],
        files: [{path: 'Settings', index: 'M', worktree: 'U', unchecked: true}],
        log: 'abcdef\tAuthor\t2 hours ago\tSettings', upstream: 'origin/Changes', ahead: 0, behind: 0,
        worktrees: [{branch: 'History', worktree: 'Settings'}], push_to: 'origin/Changes',
        remotes: ['Settings'], stashes: []}));
    };
    const findButton = (label, root = host) => [...root.querySelectorAll('button')].find(b => b.textContent.trim() === label);
    const click = (label, root = host) => {
      const b = findButton(label, root);
      check(b, `Git button: ${label}`);
      b.click();
    };
    const tab = (name) => host.querySelector(`button[data-name="${name}"]`).click();
    const confirm = async (label, title, detail, root = host, exact = false) => {
      click(label, root);
      const isDialog = () => [...document.querySelectorAll('dialog[open]')]
        .find(d => d.querySelector('h2')?.textContent === title);
      check(await until(isDialog), `Git dialog: ${title}`);
      const dlg = isDialog();
      const p = dlg.querySelector('p')?.textContent;
      check(exact ? p === detail : p?.includes(detail), `Git dialog detail: ${p}`);
      check(await until(() => findButton(t('Cancel', '取消'), dlg)), 'Git dialog cancellation localized');
      click(t('Cancel', '取消'), dlg);
    };
    try {
      await window.freehandWorkbench.render('git', host);
      check(host.querySelector('.git-branch b').textContent === 'Changes', 'Git branch name unchanged');
      check([...host.querySelectorAll('.wb-tabs button')].map(x => x.textContent).join('|') ===
        t('Changes|History|Branches|Remotes|Worktrees', '改动|历史|分支|远程仓库|工作树'), 'Git tab labels');
      check(await until(() => findButton(t('Preview', '预览'))), 'Git file tools localized');
      const file = host.querySelector('.git-files input');
      check(file.getAttribute('aria-label') === t('Select Settings', '选择 Settings'), 'Git path accessibility label');
      file.click();
      await confirm(t('Discard unstaged…', '丢弃未暂存的改动…'), t('Discard unstaged changes?', '丢弃未暂存的改动？'),
        'Settings', host, true);
      await confirm(t('Commit staged', '提交暂存改动'), t('Commit staged files?', '提交已暂存的文件？'),
        t('Only the index is committed.', '仅提交暂存区中的内容。'));
      tab('History');
      check(host.querySelector('.git-content').textContent.includes(t('No stashes', '没有贮藏')), 'Git stash empty state');
      host.querySelector('.commit-row').click();
      check(await until(() => host.querySelector('pre.git-patch').textContent.includes(t('[Truncated]', '[已截断]'))),
        'Git truncated history indicator');
      check(host.querySelector('pre.git-patch').textContent.startsWith('Settings\n'), 'Git history output unchanged');
      tab('Branches');
      await confirm(t('Merge…', '合并…'), t('Merge branch?', '合并分支？'),
        t('Merge Changes into Changes?', '将分支 Changes 合并到 Changes？'));
      tab('Remotes');
      check(host.querySelector('.git-content .card .what b').textContent === 'Settings', 'Git remote name unchanged');
      await confirm(t('Remove…', '移除…'), t('Remove remote?', '移除远程仓库？'),
        t('Local branches and commits are kept.', '本地分支和提交会保留。'));
      tab('Worktrees');
      check(host.querySelector('.git-content .card .what span').textContent === 'Settings', 'Git worktree path unchanged');
      await confirm(t('Remove…', '移除…'), t('Remove worktree?', '移除工作树？'),
        t('The branch and history are kept.', '分支和提交历史会保留。'));
      host.querySelector('.git-options').click();
      const popup = get('.pop');
      check(findButton(t('Fetch', '获取'), popup), 'Git fetch menu item');
      await confirm(t('Push', '推送'), t('Push', '推送'), t('Push goes to origin/Changes.', '推送目标：origin/Changes。'), popup);
      toast('settings', null, 'raw');
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      check(document.querySelector('.toast-message.raw')?.textContent === 'settings', 'Git raw output unchanged');
      check(gitWrites === 0, 'Git UI checks must not write repository state');
    } finally {
      window.fetch = originalFetch;
      host.remove();
    }
  };

  const serviceMessages = async (zh) => {
    const t = (en, cn) => zh ? cn : en;
    const originalFetch = window.fetch;
    const box = document.createElement('div');
    get('#side').append(box);
    const deleting = view.deleting;
    const deletionError = "Close this conversation's integrated terminals before deleting it.";
    const terminalError = "No such terminal in this session.";
    const detailError = "The working folder is missing. Restore it or start a conversation in another folder.";
    const unknown = 'Settings'; // This would have a translation in the regular UI dictionary.
    let deletes = 0, workbenchError = detailError;
    window.fetch = (url, options) => {
      const path = new URL(url, location.href).pathname;
      if (path === '/api/sessions/test-text-only/delete') {
        deletes++;
        return Promise.resolve(Response.json({error: deletionError}, {status: 409}));
      }
      if (path === '/api/workbench/trash') {
        return Promise.resolve(Response.json({error: workbenchError}, {status: 409}));
      }
      return originalFetch(url, options);
    };
    try {
      const attempt = deleteSession('test-text-only', 'Settings');
      const deleteButton = () => [...document.querySelectorAll('dialog[open] button')]
        .find(x => x.textContent === t('Delete', '删除'));
      check(await until(deleteButton), 'Delete confirmation opens');
      deleteButton().click();
      await attempt;
      const expected = t(deletionError, '请先关闭此会话的集成终端，再删除会话。');
      check(await until(() => get('#notice span')?.textContent === expected), 'Delete conflict notice is localized');
      check(deletes === 1 && view.diag.at(-1)?.detail.includes(deletionError), 'Original service error remains in diagnostics');
      await window.freehandWorkbench.render('trash', box);
      check(await until(() => box.querySelector('.wb-error')?.textContent === t(detailError,
        '工作目录已不存在。请恢复该目录，或在其他目录新建会话。')), 'Workbench error shown in UI language');
      workbenchError = unknown;
      await window.freehandWorkbench.render('trash', box);
      const terminal = document.createElement('div');
      terminal.className = 'term-status';
      terminal.textContent = terminalError;
      const preview = document.createElement('div');
      preview.className = 'preview-error';
      preview.textContent = 'This file is too large to preview (limit 8 MB). Download it or open it with an app instead.';
      box.append(terminal, preview);
      const shell = document.createElement('pre');
      shell.textContent = deletionError;
      box.append(shell);
      check(await until(() => terminal.textContent === t(terminalError, '此会话中没有该终端。')), 'Terminal error localized');
      check(await until(() => preview.textContent === t('This file is too large to preview (limit 8 MB). Download it or open it with an app instead.',
        '文件太大，无法预览（上限 8 MB）。请下载或用应用打开。')), 'Preview error keeps dynamic size');
      check(box.querySelector('.wb-error')?.textContent === unknown && shell.textContent === deletionError,
        'Unknown service errors and raw command output remain untouched');
    } finally {
      view.deleting = deleting;
      window.fetch = originalFetch;
      notice('');
      box.remove();
    }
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
  await gitTranslations(true);
  await serviceMessages(true);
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
  get('dialog[open] .settings-close')?.click();
  await gitTranslations(false);
  await serviceMessages(false);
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
        console.log("Service notices, Git translations, contrast and language switching verified");
        const frame = await smokeFrame(win.webContents);''')
    instrumented = replace(instrumented, 'console.error("The desktop smoke check could not capture a rendered page.");',
                           'console.error(error.message);')
    try:
        (install / ASAR).write_bytes(pack(header, data, {'main.js': instrumented.encode()}))
        smoke(install, 'Service notices, Git translations, contrast and language switching verified')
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
