"""Prepare the same engine controls for both installation paths. No device access."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import tarfile
from tempfile import NamedTemporaryFile


ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / 'snapshots/2026-12-12-boost'
ENGINE = ROOT / 'jetson'


def manifest(sources):
    """Merge the recorded file lists, including shared boost dependencies once."""
    files = {}
    for source in sources:
        for line in source.read_text().splitlines():
            digest, name = line.split('  ', 1)
            name = name.removeprefix('./')
            if (not re.fullmatch('[0-9a-f]{64}', digest)
                    or not re.fullmatch('[a-zA-Z0-9_./-]+', name)
                    or Path(name).is_absolute() or '..' in name.split('/')
                    or name == '.' or str(Path(name)) != name):
                raise ValueError('Invalid runtime manifest entry')
            if files.setdefault(name, digest) != digest:
                raise ValueError('Runtime manifests disagree on ' + name)
    return ''.join(f'{files[name]}  {name}\n' for name in sorted(files)).encode()


def controls():
    profiles = ('boost72', 'boost')
    files = {}
    for name in profiles:
        profile = (ENGINE / f'profile.{name}').read_bytes()
        if profile != f'IQ1_M q8-4 32768 512 0 shortlist {name}\n'.encode():
            raise ValueError('Requalify changed profile ' + name)
        files[f'engine/profile.{name}'] = profile
        files[f'engine/{name}.sha256'] = (ENGINE / f'{name}.sha256').read_bytes()
    files['engine/profile'] = files['engine/profile.boost72']
    for name in ('qwen4', 'serve'):
        files['engine/' + name] = (ENGINE / name).read_bytes()

    # These are expected external inputs. No binaries, models or host files.
    files['required.sha256'] = manifest([
        ROOT / 'results/2026-12-13/lab-35/stock.sha256',
        SNAPSHOT / 'weights.sha256', ENGINE / 'boost.sha256', ENGINE / 'boost72.sha256'])
    if len(files['required.sha256'].splitlines()) != 18:
        raise ValueError('Incomplete reference inventory')
    return files


def contents():
    from ga1a_os.baseline import report
    from jetson.speed71.release import EVIDENCE, validate
    validate(EVIDENCE)
    files = controls()
    files['PREFLIGHT.txt'] = Path(__file__).with_name('PREFLIGHT.txt').read_bytes()
    files['baseline.json'] = (json.dumps(report(), indent=2, allow_nan=False) + '\n').encode()
    for name in ('LICENSE', 'THIRD_PARTY.md', 'LICENSES/llama.cpp.txt'):
        files[name] = (ROOT / name).read_bytes()
    files['controls.sha256'] = ''.join(
        f'{sha256(data).hexdigest()}  {name}\n' for name, data in sorted(files.items())
    ).encode()
    return files


def build(destination):
    """Publish only a complete private archive. Never replace an existing name."""
    files = contents()
    with NamedTemporaryFile(dir=destination.parent) as temp:
        with tarfile.open(fileobj=temp, mode='w') as archive:
            for name, data in sorted(files.items()):
                item = tarfile.TarInfo('ga1a-preflight/' + name)
                item.size = len(data)
                item.mode = 0o700 if name in ('engine/qwen4', 'engine/serve') else 0o600
                archive.addfile(item, BytesIO(data))
        temp.flush()
        os.link(temp.name, destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new local .tar file in an existing directory')
    args = parser.parse_args()
    try:
        build(args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print('Prepared engine controls and reference hashes only. No weights, binaries or boot image.')
