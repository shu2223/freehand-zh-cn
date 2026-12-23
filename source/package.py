"""Create a reproducible Release ZIP and SHA-256 checksum from the built patch."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / 'freehand-zh-CN-0.1.6'
ARCHIVE = ROOT / 'freehand-zh-CN-0.1.6-win-x64.zip'


def main():
    (BUNDLE / 'LICENSE').write_bytes((ROOT / 'LICENSE').read_bytes())
    manifest = json.loads((BUNDLE / 'manifest.json').read_bytes())
    names = {'LICENSE', 'THIRD_PARTY_NOTICES.md', 'README.md', 'Install.cmd', 'Restore.cmd',
             'Patch.ps1', 'manifest.json'}
    for entry in manifest['files']:
        path = 'payload/' + entry['payload']
        if hashlib.sha256((BUNDLE / path).read_bytes()).hexdigest() != entry['localized']:
            raise ValueError(f'Invalid payload: {path}')
        names.add(path)
    with zipfile.ZipFile(ARCHIVE, 'w') as bundle:
        for name in sorted(names):
            content = (BUNDLE / name).read_bytes()
            if not name.startswith('payload/'):
                content = content.replace(b'\r\n', b'\n')
            if name.endswith('.cmd'):
                content = content.replace(b'\n', b'\r\n')
            member = zipfile.ZipInfo(f'{BUNDLE.name}/{name}', date_time=(2026, 12, 23, 0, 0, 0))
            bundle.writestr(member, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(ARCHIVE) as bundle:
        if bundle.testzip() is not None:
            raise ValueError('ZIP integrity check failed')
    digest = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
    line = f'{digest}  {ARCHIVE.name}\n'
    (ROOT / 'SHA256SUMS.txt').write_bytes(line.encode('ascii'))
    print(line, end='')


if __name__ == '__main__':
    main()
