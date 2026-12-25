"""The normal Windows icons should select the enhanced profile without changing the original install."""
import os
import runpy
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


def test_only_the_launched_window_gets_the_enhanced_profile(tmp_path, monkeypatch):
    root = tmp_path / 'Freehand test'
    cli = root / 'dist' / 'runtime' / 'Scripts' / 'freehand.exe'
    app = tmp_path / 'Programs' / 'freehand-desktop' / 'Freehand.exe'
    for file in (cli, app):
        file.parent.mkdir(parents=True)
        file.touch()
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    monkeypatch.setenv('USERPROFILE', str(tmp_path))
    monkeypatch.setenv('FREEHAND_HOME', 'unchanged')
    monkeypatch.setenv('FREEHAND_SESSION', 'unrelated')
    calls = []
    monkeypatch.setattr(subprocess, 'Popen', lambda args, **kwargs: calls.append((args, kwargs)))
    launch = runpy.run_path(str(SCRIPTS / 'enhanced_desktop.py'))['launch']
    launch(root)
    (args, options), = calls
    home = tmp_path / '.freehand-exec'
    assert args == [str(app), f'--user-data-dir={home / "electron"}']
    assert options['env']['FREEHAND_HOME'] == str(home) and options['env']['FREEHAND_BIN'] == str(cli)
    assert 'FREEHAND_SESSION' not in options['env']
    assert os.environ['FREEHAND_SESSION'] == 'unrelated' and os.environ['FREEHAND_HOME'] == 'unchanged'
    cli.unlink()
    with pytest.raises(FileNotFoundError):
        launch(root)
    assert len(calls) == 1


@pytest.mark.skipif(os.name != 'nt', reason='Windows shell links')
def test_windows_shortcuts_are_reversible_and_preserve_unrelated_links(tmp_path):
    root = tmp_path / 'test checkout'
    (root / 'scripts').mkdir(parents=True)
    shutil.copy(SCRIPTS / 'desktop-shortcuts.ps1', root / 'scripts')
    for path in ('dist/runtime/Scripts/pythonw.exe', 'dist/runtime/Scripts/freehand.exe', 'scripts/enhanced_desktop.py',
                 'start-desktop.cmd', 'Programs/freehand-desktop/Freehand.exe'):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).touch()
    for folder in ('icons', 'menu'):
        (root / folder).mkdir()
    # Always supply both temporary folders, never the user's own shell folders.
    subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', r'''
        $ErrorActionPreference = 'Stop'
        $env:USERPROFILE = $env:LOCALAPPDATA = $pwd.Path
        $w = New-Object -ComObject WScript.Shell
        $argsForTest = @{ Desktop = "$pwd\icons"; Programs = "$pwd\menu" }
        $install = "$pwd\scripts\desktop-shortcuts.ps1"
        $original = "$pwd\Programs\freehand-desktop\Freehand.exe"
        $names = @('icons\Freehand.lnk','menu\Freehand.lnk','icons\Freehand extra.lnk','icons\Freehand custom.lnk')
        foreach ($name in $names) {
            $s = $w.CreateShortcut("$pwd\$name")
            $s.TargetPath = if ($name -like '*extra*') { "$pwd\start-desktop.cmd" } else { $original }
            if ($name -like '*custom*') { $s.Arguments = 'custom' }
            $s.Save()
        }
        & $install @argsForTest
        & $install @argsForTest
        foreach ($name in $names[0..2]) {
            $s = $w.CreateShortcut("$pwd\$name")
            if ($s.TargetPath -ne "$pwd\dist\runtime\Scripts\pythonw.exe") { throw 'wrong target' }
            if ($s.Arguments -ne ('-I -S "' + $pwd.Path + '\scripts\enhanced_desktop.py"')) { throw 'wrong args' }
        }
        if ($w.CreateShortcut("$pwd\$($names[3])").TargetPath -ne $original) { throw 'changed custom shortcut' }
        & $install @argsForTest -Restore
        foreach ($name in $names[0..2]) {
            $target = if ($name -like '*extra*') { "$pwd\start-desktop.cmd" } else { $original }
            if ($w.CreateShortcut("$pwd\$name").TargetPath -ne $target) { throw 'restore failed' }
        }
    '''], cwd=root, check=True)
