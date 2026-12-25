"""Verify the enhanced source kit in a fresh checkout, without using the real desktop or profile."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'enhanced'))
import prepare


def verify(temp: Path, source: Path | None, runtime: bool):
    target = temp / 'source tree'
    prepare.prepare(target, str(source.resolve(strict=True)) if source else prepare.UPSTREAM)
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=target).decode().strip() == prepare.REVISION
    try:
        prepare.prepare(target)
    except FileExistsError:
        pass
    else:
        raise AssertionError('Must not overwrite an existing checkout')
    home = temp / 'profile'
    assert prepare.enable_new_profile(home)
    config = home / 'config.json'
    assert json.loads(config.read_bytes()) == {'persistent_exec': True}
    custom = b'{"persistent_exec": false, "tool_metrics": false}'
    config.write_bytes(custom)
    assert not prepare.enable_new_profile(home) and config.read_bytes() == custom
    for name in ('app', 'i18n', 'workbench', 'welcome-motion', 'toolstats'):
        subprocess.run(['node', '--check', f'src/freehand/web/{name}.js'], cwd=target, check=True)
    web = target / 'src/freehand/web'
    assert '工具调用分析' in (web / 'i18n.js').read_text(encoding='utf-8')
    assert 'language: "zh"' in (web / 'workbench.js').read_text(encoding='utf-8')
    assert 'toolstats.js' in (web / 'index.html').read_text(encoding='utf-8')
    assert (target / 'scripts/desktop-shortcuts.ps1').is_file()
    if runtime:
        with patch.object(Path, 'home', return_value=temp), patch.dict(os.environ, FREEHAND_HOME=str(home)):
            prepare.install(target)
        cli = target / 'dist/runtime/Scripts/freehand.exe'
        env = dict(os.environ, FREEHAND_HOME=str(home))
        data = subprocess.check_output([str(cli), 'stats', '--tools', '--json'], env=env, cwd=temp)
        assert json.loads(data)['calls'] == 0 and config.read_bytes() == custom
        assert (target / 'dist/runtime/Lib/site-packages/freehand/web/toolstats.js').is_file()
    print('Enhanced kit checks passed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='use a local upstream Git repository instead of GitHub')
    parser.add_argument('--runtime', action='store_true', help='also build and test the isolated Windows runtime')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='fh-verify-') as tmp:
        verify(Path(tmp), args.source, args.runtime)
