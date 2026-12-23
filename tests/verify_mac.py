"""Exercise installation, restore and the shared browser checks on an isolated Mac app copy."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time
from unittest.mock import patch

from verify import RENDERER_CHECK
from macos import patch as mac
from source import build


def ui_checks(app, temp):
    asar = app / 'Contents/Resources/app.asar'
    raw = asar.read_bytes()
    header, data = build.read_asar(raw)
    main = build.contents(header['files']['main.js'], data).decode()
    main = build.replace(main, '      console.log(JSON.stringify(report));', '''      try {
        const menu = () => Menu.getApplicationMenu().items[1].label;
        if (menu() !== '文件') throw new Error('Chinese native menu');
        await win.webContents.executeJavaScript(''' + json.dumps(RENDERER_CHECK) + ''');
        if (menu() !== 'File') throw new Error('English native menu');
        console.log('Mac UI checks passed');
      } catch (err) { console.error(err.stack); app.exit(2); return; }
      console.log(JSON.stringify(report));''')
    asar.write_bytes(build.pack(header, data, {'main.js': main.encode()}))
    mac.sign(app)
    user = temp / 'home'
    user.mkdir()
    env = dict(HOME=str(user), TMPDIR=str(user) + '/', FREEHAND_HOME=str(user / '.freehand'),
               FREEHAND_WEB_IDLE_S='8', FREEHAND_DESKTOP_SMOKE='1', PATH='/usr/bin:/bin:/usr/sbin:/sbin',
               LANG='en_US.UTF-8')
    result = subprocess.run([app / 'Contents/MacOS/Freehand'], cwd=user, env=env, timeout=60,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(result.stdout)
    result.check_returncode()
    assert 'Mac UI checks passed' in result.stdout and '"ready":true' in result.stdout
    for _ in range(60):
        if not (user / '.freehand/web.json').exists():
            break
        time.sleep(0.25)
    asar.write_bytes(raw)
    mac.sign(app)
    mac.require_state(app, 'localized')


def test(original, temp):
    app = temp / 'Freehand.app'
    backup = temp / 'backup/Original'
    mac.require_state(original, 'original')
    subprocess.run(['/usr/bin/ditto', original, app], check=True)
    # Only this newly created, private copy is ever exchanged, not the user's running app.
    with patch.object(mac, 'require_closed'):
        mac.apply(app, backup, 'install')
        mac.apply(app, backup, 'install')
        mac.require_state(app, 'localized')
        ui_checks(app, temp)
        unexpected = app / 'Contents/Resources/freehand/_internal/freehand/web/app.css'
        css = unexpected.read_bytes()
        unexpected.write_bytes(css + b'\n/* third-party change */')
        mac.sign(app)
        try:
            mac.apply(app, backup, 'restore')
        except ValueError as exc:
            assert '拒绝覆盖' in str(exc)
        else:
            raise AssertionError('Unknown file was overwritten')
        unexpected.write_bytes(css)
        mac.sign(app)
        mac.apply(app, backup, 'restore')
        mac.apply(app, backup, 'restore')
        mac.require_state(app, 'original')
        subprocess.run(['/usr/bin/diff', '-qr', '--no-dereference', original, app], check=True)
    print('Install, unknown-build protection and original restore verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=mac.DEFAULT_APP, help='unmodified Freehand.app')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='freehand-zh-verify-') as tmp:
        test(args.app.resolve(), Path(tmp).resolve())
