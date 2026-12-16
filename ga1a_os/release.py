"""Download signed GA1A release assets. No credentials, proxies or executable downloads in checks."""
from contextlib import closing
from http.client import HTTPSConnection, HTTPException
import os
from pathlib import Path
import stat
import subprocess
import tempfile
from urllib.parse import urlsplit

from ga1a_os import package, updates
from ga1a_os.package import require

PUBLIC = Path(__file__).resolve().with_name('release.pub')
OPENSSL = '/usr/bin/openssl'
MAX_ARCHIVE = 32 * 1024**2
MAX_SIGNATURE = 384  # Exact width of an RSA-3072 signature
CDNS = {'release-assets.githubusercontent.com', 'objects.githubusercontent.com'}


def verify(data, signature):
    """Use the key shipped with this installation, never a key from release metadata."""
    require(len(signature) == MAX_SIGNATURE, 'Invalid GA1A signature length')
    with tempfile.NamedTemporaryFile() as sig:
        sig.write(signature)
        sig.flush()
        result = subprocess.run([OPENSSL, 'dgst', '-sha256', '-verify', PUBLIC, '-signature', sig.name],
                                input=data, capture_output=True, timeout=30, env={'PATH': '/usr/bin:/bin'})
    require(result.returncode == 0, 'GA1A signature verification failed')


def asset(assets, name, limit):
    matches = [item for item in assets if isinstance(item, dict) and item.get('name') == name]
    require(len(matches) == 1, 'Expected one published ' + name)
    item, = matches
    number, size = item.get('id'), item.get('size')
    require(item.get('state') == 'uploaded' and type(number) is int and 0 < number < 2**63
            and type(size) is int and 0 < size <= limit, 'Invalid asset metadata for ' + name)
    host = 'api.github.com'
    path = f'{updates.REPOSITORY}/releases/assets/{number}'
    for hop in range(2):
        with closing(HTTPSConnection(host, timeout=15)) as client:
            client.request('GET', path, headers={'User-Agent': 'GA1A', 'Accept': 'application/octet-stream'})
            with client.getresponse() as response:
                if response.status == 302 and hop == 0:
                    location = urlsplit(response.getheader('Location', ''))
                    require(location.scheme == 'https' and location.netloc in CDNS
                            and location.path.startswith('/') and not location.fragment,
                            'Unexpected release download host')
                    host = location.netloc
                    path = location.path + ('?' + location.query if location.query else '')
                    continue
                require(response.status == 200, 'Release download failed')
                data = response.read(size + 1)
                require(len(data) == size, 'Incomplete or oversized release asset')
                return data


def fetch(before):
    try:
        row = updates.github(updates.REPOSITORY + '/releases/latest')
        version = updates.stable_version(row)
        require(version, 'No published stable GA1A release found')
        if before and updates.numbers(version) <= updates.numbers(before):
            return None
        assets = row.get('assets')
        require(isinstance(assets, list), 'Missing release assets')
        name = f'ga1a-{version}.pyz'
        signature = asset(assets, name + '.sig', MAX_SIGNATURE)
        data = asset(assets, name, MAX_ARCHIVE)
    except (OSError, HTTPException, RecursionError):
        # A redirect may contain a private, short-lived query string.
        raise ValueError('GitHub download interrupted. Retry when online') from None
    verify(data, signature)
    return version, data, signature


def cached(root, version):
    updates.numbers(version)
    folder = root / 'archives' / version
    require(folder.resolve() == folder, 'Linked archive cache')
    package.private(folder.parent)
    package.private(folder)

    def read(name, limit):
        path = folder / name
        package.private(path, stat.S_IFREG | 0o600)
        with path.open('rb') as stream:
            data = stream.read(limit + 1)
        require(0 < len(data) <= limit, 'Invalid cached release size')
        return data

    data = read('ga1a.pyz', MAX_ARCHIVE)
    signature = read('ga1a.pyz.sig', MAX_SIGNATURE)
    verify(data, signature)
    return version, data, signature


def retain(root, version, data, signature):
    """Called under the package lock. Keep a verified pair for offline rollback before switching."""
    archives = root / 'archives'
    archives.mkdir(mode=0o700, exist_ok=True)
    package.private(archives)
    target = archives / version
    if os.path.lexists(target):
        require(cached(root, version) == (version, data, signature), 'Conflicting cached release')
        return
    with tempfile.TemporaryDirectory(dir=archives) as work:
        folder = Path(work) / 'pair'
        folder.mkdir(mode=0o700)
        for name, payload in [('ga1a.pyz', data), ('ga1a.pyz.sig', signature)]:
            with (folder / name).open('xb') as stream:
                os.fchmod(stream.fileno(), 0o600)
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
        folder.rename(target)
