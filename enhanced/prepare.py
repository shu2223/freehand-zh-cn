"""Materialize a pinned FreeHand checkout with the enhanced runtime and Simplified Chinese web resources."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
UPSTREAM = 'https://github.com/microsoft/FreeHand.git'
REVISION = 'e8dfbed8698628f766c4ee719cbe7df94e4cf20e'


def prepare(target: Path, source: str = UPSTREAM) -> None:
    if target.exists() or target.is_symlink():
        raise FileExistsError(f'Refusing to replace an existing path: {target}')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='fh-build-', dir=target.parent) as tmp:
        root = Path(tmp) / 'source'
        root.mkdir()

        def git(*args: str) -> None:
            subprocess.run(['git', *args], cwd=root, check=True)

        git('init', '--quiet')
        git('fetch', '--no-tags', '--depth=1', '--quiet', source, REVISION)
        git('checkout', '--quiet', '--detach', REVISION)
        patch = str(HERE / 'freehand-exec.patch')
        git('apply', '--check', '--index', patch)
        git('apply', patch)
        overlay = HERE / 'overlay'
        for path in overlay.rglob('*'):
            if path.is_file() and path.suffix in ('.py', '.js', '.css', '.ps1', '.cmd', '.md'):
                dest = root / path.relative_to(overlay)
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open('xb') as stream:
                    stream.write(path.read_bytes())

        # Use the same translations as the installers, not a copy of an older installed web application.
        sys.path.insert(0, str(HERE.parent / 'source'))
        import build
        for name, transform in build.config().items():
            if name.startswith(build.WEB):
                web = root / 'src/freehand/web' / name[len(build.WEB):]
                web.write_bytes(transform(web.read_bytes()))
        root.rename(target)


def enable_new_profile(home: Path) -> bool:
    home.mkdir(parents=True, exist_ok=True)
    try:
        with (home / 'config.json').open('x', encoding='utf-8') as f:
            f.write('{"persistent_exec": true}\n')
        return True
    except FileExistsError:
        return False  # Keep even an explicit opt-out; the user may have an existing enhanced profile.


def install(root: Path) -> None:
    runtime = root / 'dist/runtime'
    env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(runtime))
    env.pop('VIRTUAL_ENV', None)
    subprocess.run(['uv', 'sync', '--frozen', '--no-dev', '--no-editable', '--python', '3.11'],
                   cwd=root, env=env, check=True)
    subprocess.run([str(runtime / 'Scripts/freehand.exe'), '--version'], cwd=root, check=True)
    if not enable_new_profile(Path.home() / '.freehand-exec'):
        print('Existing .freehand-exec/config.json preserved. Check persistent_exec and tool_metrics there.')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path, help='new directory only; never an existing checkout')
    parser.add_argument('--source', type=Path, help='local FreeHand Git repository containing the pinned revision')
    parser.add_argument('--install', action='store_true', help='also build a Windows runtime and initialize the profile')
    args = parser.parse_args()
    if not shutil.which('git'):
        parser.error('Git is required.')
    if args.install:
        if os.name != 'nt' or not shutil.which('uv'):
            parser.error('Desktop installation requires Windows and uv.')
        desktop = Path(os.environ['LOCALAPPDATA']) / 'Programs/freehand-desktop/Freehand.exe'
        if not desktop.is_file():
            parser.error(f'Install Freehand Desktop first: {desktop}')
    target = args.target.absolute()
    prepare(target, str(args.source.resolve(strict=True)) if args.source else UPSTREAM)
    if args.install:
        install(target)
    print(f'Ready: {target}')


if __name__ == '__main__':
    main()
