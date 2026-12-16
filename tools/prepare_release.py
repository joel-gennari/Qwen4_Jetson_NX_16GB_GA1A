"""Build and sign a reviewed clean main commit locally. Never tag, push or publish."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ga1a_os import package, release, updates
from ga1a_os.package import require
from tools import audit


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def sign(key, archive):
    info = key.lstat()
    require(key.resolve() == key and not key.is_relative_to(ROOT) and info.st_uid == os.getuid()
            and info.st_mode == stat.S_IFREG | 0o600 and info.st_nlink == 1, 'Unsafe signing key')
    package.private(key.parent)
    data = archive.read_bytes()
    require(0 < len(data) <= release.MAX_ARCHIVE, 'Unexpected package size')
    signature = subprocess.run([release.OPENSSL, 'dgst', '-sha256', '-sign', key], input=data,
                               stdout=subprocess.PIPE, check=True, timeout=30,
                               env={'PATH': '/usr/bin:/bin'}).stdout
    release.verify(data, signature)
    with archive.with_suffix('.pyz.sig').open('xb') as out:
        out.write(signature)


def prepare(output):
    require(git('branch', '--show-current') == 'main' and not git('status', '--porcelain'),
            'Use a clean main checkout')
    commit = git('rev-parse', 'HEAD')
    version = updates.current()
    require(not git('tag', '--list', 'v' + version), 'This version is already tagged')
    require(not os.path.lexists(output) and not output.is_relative_to(ROOT)
            and output.parent.is_dir(), 'Choose a new output directory outside Git')
    subprocess.run([sys.executable, '-IB', 'tools/audit.py', '--history'], cwd=ROOT, check=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / 'release'
        stage.mkdir(mode=0o700)
        source = stage / f'ga1a-{version}-source.zip'
        git('archive', '--format=zip', f'--prefix=ga1a-{version}/', '-o', str(source), commit)
        with zipfile.ZipFile(source) as bundle:
            require(bundle.testzip() is None, 'Source archive failed verification')
            bundle.extractall(tmp)
        checkout = Path(tmp) / f'ga1a-{version}'
        archive = stage / f'ga1a-{version}.pyz'
        # Build only from tracked files, without credentials, ignored files or local settings.
        subprocess.run([sys.executable, '-EsB', '-m', 'ga1a_os.package', 'build', archive,
                        '--version', version], cwd=checkout, check=True, stdout=subprocess.DEVNULL)
        target, _, files = package.read_package(archive)
        require(target == version and files == package.contents(), 'Source and package disagree')
        for name, data in files.items():
            require(not list(audit.findings(name, data)), 'Audit issue in ' + name)
        require(commit == git('rev-parse', 'HEAD') and not git('status', '--porcelain'),
                'Source changed during preparation')
        sign(Path.home() / '.config/ga1a-release/signing.key', archive)
        checks = ''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in sorted(stage.iterdir()))
        (stage / 'SHA256SUMS').write_text(checks)
        stage.rename(output)
    print(f'GA1A v{version} prepared locally from {commit}. Review {output} before publishing.')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output', type=Path)
    os.umask(0o077)
    prepare(cli.parse_args().output.expanduser().resolve())
