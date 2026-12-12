"""Build a private development-only copy of the existing effort client."""
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
QUALITY = HERE.parent
FILES = {
    'edits/cases.py': HERE/'cases.py',
    'edits/__init__.py': QUALITY/'edits/__init__.py',
    'effort/trial.py': QUALITY/'effort/trial.py',
    'effort/edit_trial.py': QUALITY/'effort/edit_trial.py',
    'edit_live': QUALITY/'effort/edit_live',
}


def prepare(folder):
    # Keep the historical client, data, split names and all manifests untouched.
    blobs = {name: source.read_bytes() for name, source in FILES.items()}
    manifest = [f'{hashlib.sha256(blob).hexdigest()}  {name}' for name, blob in blobs.items()]
    if manifest != (HERE/'frozen.sha256').read_text().splitlines():
        raise ValueError('Development edits or comparison client changed')
    folder.mkdir(mode=0o700)
    for name, blob in blobs.items():
        path = folder/name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(blob)
    with (folder/'edits/frozen.sha256').open('x') as f:
        for line in manifest:
            if '  edits/' in line:
                print(line.replace('  edits/', '  '), file=f)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python3 -B quality/edits_more/prepare.py FRESH_DIRECTORY')
    prepare(Path(sys.argv[1]))
