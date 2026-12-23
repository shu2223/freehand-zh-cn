"""Offline patch for the verified ad-hoc signed macOS arm64 Freehand 0.1.6 build."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import plistlib
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from source import build

HASHES = json.loads((HERE / 'fingerprints.json').read_bytes())
DEFAULT_APP = Path('/Applications/Freehand.app')
BACKUPS = Path.home() / 'Library/Application Support/Freehand-zh-CN/0.1.6-arm64'


def header_hash(raw):
    size, = struct.unpack_from('<I', raw, 12)
    return build.sha(raw[16:16 + size])


def state(app):
    contents = app / 'Contents'
    if not contents.is_dir() or contents.is_symlink():
        raise ValueError(f'找不到有效的应用：{app}')
    info = plistlib.loads((contents / 'Info.plist').read_bytes())
    if (info.get('CFBundleIdentifier'), info.get('CFBundleShortVersionString')) != ('com.microsoft.freehand', '0.1.6'):
        raise ValueError('只支持 Freehand 0.1.6。')
    subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', app], check=True)
    integrity = info.get('ElectronAsarIntegrity', {}).get('Resources/app.asar', {})
    if integrity.get('hash') != header_hash((contents / 'Resources/app.asar').read_bytes()):
        raise ValueError('Electron 资源完整性校验失败。')
    for kind, hashes in HASHES.items():
        if all(build.sha((contents / name).read_bytes()) == digest for name, digest in hashes.items()):
            return kind
    raise ValueError('不匹配的构建或已修改的文件，拒绝覆盖。')


def require_state(app, expected):
    if state(app) != expected:
        raise ValueError(f'文件状态不符合预期：{app} ({expected})')


def sign(app):
    plist = app / 'Contents/Info.plist'
    old = plistlib.loads(plist.read_bytes())['ElectronAsarIntegrity']['Resources/app.asar']['hash']
    new = header_hash((app / 'Contents/Resources/app.asar').read_bytes())
    plist.write_text(build.replace(plist.read_text(encoding='utf-8'), old, new), encoding='utf-8')
    subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-',
                    '--preserve-metadata=identifier,entitlements,flags', app], check=True)


def localize(candidate):
    require_state(candidate, 'original')
    resources = candidate / 'Contents/Resources'
    for name, patch in build.config(mac=True).items():
        path = resources / Path(name).relative_to('resources')
        if path.resolve() != path:
            raise ValueError(f'拒绝写入符号链接：{path}')
        path.write_bytes(patch(path.read_bytes()))
    shutil.copyfile(ROOT / 'LICENSE', resources / 'LICENSE.zh-CN.txt')
    shutil.copyfile(ROOT / 'freehand-zh-CN-0.1.6/THIRD_PARTY_NOTICES.md', resources / 'THIRD_PARTY_NOTICES.zh-CN.md')
    sign(candidate)


def exchange(left, right):
    # macOS RENAME_SWAP: keep the bundle path intact and never expose a half-written Contents.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renamex_np(os.fsencode(left), os.fsencode(right), 0x00000002):
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))


def require_closed():
    result = subprocess.run(['/usr/bin/pgrep', '-x', 'Freehand'], stdout=subprocess.DEVNULL)
    if result.returncode != 1:
        raise ValueError('请先用 ⌘Q 完全退出 Freehand，再重试。')


def apply(app, backup, action):
    before = state(app)
    target = {'install': 'localized', 'restore': 'original'}[action]
    if before == target:
        print('已经是目标版本，无需修改。')
        return
    require_closed()
    if action == 'restore' and not backup.is_dir():
        raise ValueError(f'找不到原版备份：{backup}')
    backup.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if app.stat().st_dev != backup.parent.stat().st_dev:
        raise ValueError('请将 Freehand 安装在与用户目录相同的磁盘卷上。')
    with tempfile.TemporaryDirectory(dir=backup.parent) as tmp:
        candidate = Path(tmp).resolve() / 'Freehand.app'
        if not backup.exists():
            # Keep a verified copy without an .app extension, so Finder does not launch it.
            subprocess.run(['/usr/bin/ditto', app, candidate], check=True)
            require_state(candidate, 'original')
            candidate.rename(backup)
        subprocess.run(['/usr/bin/ditto', backup, candidate], check=True)
        if action == 'install':
            localize(candidate)
        require_state(candidate, target)
        require_state(app, before)
        require_closed()
        exchange(app / 'Contents', candidate / 'Contents')
        try:
            require_state(app, target)
        except BaseException:
            exchange(app / 'Contents', candidate / 'Contents')
            raise
    print('安装完成。' if action == 'install' else '已恢复原版。')
    print(f'备份：{backup}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['status', 'install', 'restore'])
    parser.add_argument('--app', type=Path, default=DEFAULT_APP)
    args = parser.parse_args()
    if sys.platform != 'darwin':
        parser.error('请在 macOS 上运行。')
    app = args.app.expanduser().resolve()
    backup = BACKUPS / build.sha(os.fsencode(app))[:16] / 'Original'
    if args.action == 'status':
        print('原版' if state(app) == 'original' else '已汉化')
        print(f'备份位置：{backup}')
    else:
        apply(app, backup, args.action)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, plistlib.InvalidFileException) as error:
        sys.exit(f'操作失败：{error}')
