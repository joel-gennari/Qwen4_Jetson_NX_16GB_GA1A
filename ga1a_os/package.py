"""Build a private GA1A zipapp or manage its files in an owner-only directory."""
import argparse
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import zipfile
import zlib

VERSION = r'[0-9]+\.[0-9]+\.[0-9]+'
EXECUTABLE = {'engine/qwen4', 'engine/serve'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def contents():
    # Only this function needs the source checkout. Never collect a tree recursively.
    from chat.jetson_chat import FILES
    from ga1a_os import engine, stage

    root = Path(__file__).resolve().parents[1]
    controls = stage.contents()
    files = {name: data for name, data in controls.items()
             if name.startswith('engine/') or name in ('LICENSE', 'LICENSES/llama.cpp.txt', 'THIRD_PARTY.md')}
    files['ga1a_os/required.sha256'] = controls['required.sha256']
    files['ga1a_os/runtime.sha256'] = engine.inventory()
    names = [*FILES, 'ga1a_worker/README.md', 'chat/LAN.md',
             'chat/lan.py', 'chat/Caddyfile.template', 'chat/editor.py',
             'chat/cline_review.py', 'chat/cline_review.html', 'chat/request_usage.py',
             'ga1a_os/PACKAGE.md', 'ga1a_os/UPDATES.md', 'ga1a_os/MODULES.md', 'ga1a_os/HEADLESS.md',
             'ga1a_os/ga1a.service', 'ga1a_os/smoke.py', 'ga1a_os/__init__.py',
             'ga1a_os/engine.py', 'ga1a_os/headless.py', 'ga1a_os/manager.py', 'ga1a_os/smoke_module.py',
             'ga1a_os/terminal.py', 'ga1a_os/composer.py', 'ga1a_os/typing_preview.py',
             'ga1a_os/moon.py', 'ga1a_os/moon_audio.py', 'ga1a_os/moon_pilot.py',
             'ga1a', 'ga1a_os/local.py', 'ga1a_os/release.py', 'ga1a_os/release.pub',
             'ga1a_os/updates.py', 'ga1a_os/upgrade.py', 'ga1a_os/package.py',
             'ga1a_os/running_sum.py', 'ga1a_os/live.py']
    names.extend('ga1a_worker/' + name + '.py' for name in (
        '__init__', '__main__', 'contracts', 'engine', 'jobs', 'lint', 'provider', 'reading', 'recovery', 'retry'))
    for name in names:
        path = root / name
        require(path.resolve() == path and path.is_file(), 'Missing or linked source ' + name)
        files[name] = path.read_bytes()
    return files


def build(output, version):
    require(re.fullmatch(VERSION, version), 'Use a numeric version such as 1.4.0')
    files = contents()
    manifest = {name: sha256(data).hexdigest() for name, data in files.items()}
    with tempfile.NamedTemporaryFile(dir=output.parent) as tmp:
        with zipfile.ZipFile(tmp, 'w') as archive:
            def add(name, data):
                archive.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
            add('__main__.py', Path(__file__).read_bytes())
            add('manifest.json', json.dumps(dict(version=version, files=manifest), sort_keys=True))
            for name, data in sorted(files.items()):
                add('payload/' + name, data)
        tmp.flush()
        os.fsync(tmp.fileno())
        digest = sha256(Path(tmp.name).read_bytes()).hexdigest()
        os.link(tmp.name, output)  # Exclusive publication, including dangling links.
    return digest


def private(path, mode=stat.S_IFDIR | 0o700):
    info = path.lstat()
    require(info.st_uid == os.getuid() and info.st_mode == mode and (stat.S_ISDIR(mode) or info.st_nlink == 1),
            'Expected a private, unlinked ' + str(path))


def directories(manifest):
    return sorted({p for name in manifest for p in Path(name).parents if p != Path('.')})


def file_mode(name):
    return 0o700 if name in EXECUTABLE else 0o600


def verify(folder, manifest):
    private(folder)
    dirs = directories(manifest)
    for p in dirs:
        private(folder / p)
    for name, digest in manifest.items():
        private(folder / name, stat.S_IFREG | file_mode(name))
        require(sha256((folder / name).read_bytes()).hexdigest() == digest, 'Changed file ' + name)
    expected = set(map(Path, manifest)).union(dirs)
    seen = {p.relative_to(folder) for d in (Path('.'), *dirs) for p in (folder / d).iterdir()}
    require(seen == expected, 'Unexpected release contents')


def read_package(source):
    with zipfile.ZipFile(source) as archive:
        meta = json.loads(archive.read('manifest.json'))
        version, manifest = meta['version'], meta['files']
        require(re.fullmatch(VERSION, version) and 'ga1a_os/headless.py' in manifest, 'Invalid package')
        files = {}
        for name, digest in manifest.items():
            require(re.fullmatch(r'[A-Za-z0-9_./-]+', name) and name != '.' and not name.startswith('/')
                    and '..' not in name.split('/') and str(Path(name)) == name, 'Invalid payload name')
            files[name] = archive.read('payload/' + name)
            require(sha256(files[name]).hexdigest() == digest, 'Invalid payload')
        return version, manifest, files


def stage_release(target, manifest, files):
    with tempfile.TemporaryDirectory(dir=target.parent) as work:
        staged = Path(work) / 'package'
        staged.mkdir(mode=0o700)
        for sub in directories(manifest):
            (staged / sub).mkdir(mode=0o700)
        for name in manifest:
            dest = staged / name
            with dest.open('xb') as out:
                os.fchmod(out.fileno(), file_mode(name))
                out.write(files[name])
        verify(staged, manifest)
        staged.rename(target)


def manage(source, action, root, *, check_change=None, before_switch=None):
    root = root.expanduser().absolute()
    if sys.platform == 'darwin' and str(root).startswith(('/var/', '/tmp/')):
        root = Path('/private', *root.parts[1:])
    require(root.resolve() == root and root != Path.home()
            and not any((p / '.git').exists() for p in (root, *root.parents)),
            'Use a dedicated directory without links outside Git')
    version, manifest, files = read_package(source)
    if action == 'install':
        root.mkdir(parents=True, mode=0o700, exist_ok=True)
    private(root)
    fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        releases, current = root / 'releases', root / 'current'
        if action == 'install':
            require(releases.is_dir() or not any(root.iterdir()), 'Choose an empty package root')
            releases.mkdir(mode=0o700, exist_ok=True)
        private(releases)
        active = os.readlink(current) if os.path.lexists(current) else None
        if active is not None:
            require(re.fullmatch('releases/' + VERSION, active), 'Unknown current link')
            private(root / active)
        if check_change:
            check_change(active, version, files)
        target = releases / version
        relative = str(target.relative_to(root))
        if action == 'install' and not os.path.lexists(target):
            stage_release(target, manifest, files)
        verify(target, manifest)
        if action == 'uninstall':
            if active == relative:
                current.unlink()
            shutil.rmtree(target)
        elif action == 'verify':
            require(active == relative, 'Selected version is not current')
        elif action in ('install', 'rollback') and active != relative:
            if before_switch:
                before_switch()
            with tempfile.TemporaryDirectory(dir=root) as work:
                link = Path(work) / 'current'
                link.symlink_to(relative)
                os.replace(link, current)
        return version
    finally:
        os.close(fd)


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    if __package__:
        cli.add_argument('action', choices=('build',))
        cli.add_argument('output', type=Path)
        cli.add_argument('--version', required=True)
    else:
        cli.add_argument('action', choices=('install', 'verify', 'rollback', 'uninstall'))
        cli.add_argument('--root', type=Path, default=Path.home() / '.local/share/ga1a-os')
    args = cli.parse_args()
    try:
        require(sys.version_info >= (3, 10), 'Use Python 3.10 or later')
        require(os.geteuid() != 0, 'Run as a regular user')
        if args.action == 'build':
            print(build(args.output, args.version), args.output)
        else:
            version = manage(sys.argv[0], args.action, args.root)
            print('GA1A', version, args.action, 'OK', args.root)
    except (ValueError, KeyError, OSError, zipfile.BadZipFile, zlib.error) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    main()
