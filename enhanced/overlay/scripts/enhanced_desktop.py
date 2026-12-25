"""Windows shortcut entry: launch the installed UI with the enhanced runtime and its own profile."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path


def launch(root: Path) -> None:
    desktop = Path(os.environ['LOCALAPPDATA']) / 'Programs' / 'freehand-desktop' / 'Freehand.exe'
    cli = root / 'dist' / 'runtime' / 'Scripts' / 'freehand.exe'
    home = Path(os.environ['USERPROFILE']) / '.freehand-exec'
    for path in (desktop, cli):
        if not path.is_file():
            raise FileNotFoundError(f'Freehand 启动文件不存在：{path}')
    # The profile also scopes Electron's single-instance lock. Never redirect other apps or the original CLI.
    env = dict(os.environ, FREEHAND_HOME=str(home), FREEHAND_BIN=str(cli))
    env.pop('FREEHAND_SESSION', None)
    subprocess.Popen([str(desktop), f'--user-data-dir={home / "electron"}'], cwd=root, env=env)


if __name__ == '__main__':
    try:
        launch(Path(__file__).resolve().parents[1])
    except OSError as exc:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(exc), 'Freehand', 0x10)
        raise SystemExit(1)
