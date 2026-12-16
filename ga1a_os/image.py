"""Prepare a private GA1A overlay or inspect prerequisites without running vendor tools."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sys
import tarfile
import tempfile
import zipfile
import zlib


HERE = Path(__file__).resolve().parent
BSP_FILES = ('tools/samplefs/nv_build_samplefs.sh', 'tools/l4t_create_default_user.sh',
             'tools/kernel_flash/l4t_initrd_flash.sh', 'apply_binaries.sh',
             'jetson-orin-nano-devkit.conf')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_linux(arch):
    require(platform.system() == 'Linux' and platform.machine() == arch,
            'Expected Linux on ' + arch)
    release = platform.freedesktop_os_release()
    require(release.get('ID') == 'ubuntu' and release.get('VERSION_ID') == '22.04',
            'Expected Ubuntu 22.04')


def check_host(bsp):
    check_linux('x86_64')
    for name in BSP_FILES:
        require((bsp / name).is_file(), 'Missing BSP file ' + name)
    root = bsp / 'rootfs'
    for folder in (root, root / 'opt'):
        require(not folder.is_symlink() and (folder.is_dir() or not folder.exists()),
                'Unsafe staging directory')
    require(root.is_dir() and root.resolve() != Path('/'), 'Missing staging rootfs')
    require(not os.path.lexists(root / 'opt/ga1a'), 'GA1A staging destination occupied')


def check_target(root=Path('/')):
    check_linux('aarch64')
    release = (root / 'etc/nv_tegra_release').read_text()
    require(release.startswith('# R36 (release), REVISION: 5.0,'), 'Expected Jetson Linux R36.5.0')
    board = (root / 'proc/device-tree/compatible').read_bytes().lower().split(b'\0')
    require(b'nvidia,p3767-0000' in board and b'nvidia,p3768-0000+p3767-0000' in board,
            'Check the Orin NX 16 GB module and P3768 carrier')
    require((root / 'usr/local/cuda/lib64/libcudart.so.12').is_file(), 'Missing CUDA 12 runtime')
    for program in ('bash', 'pgrep', 'sha256sum', 'systemctl'):
        require(shutil.which(program), 'Missing ' + program)


def installer_bytes(source, digest):
    from ga1a_os import package

    require(source.suffix == '.pyz' and source.is_file() and not source.is_symlink(),
            'Expected a regular .pyz file')
    require(source.stat().st_size <= 32 * 1024**2, 'Unexpected installer size')
    data = source.read_bytes()
    require(sha256(data).hexdigest() == digest, 'Installer SHA-256 mismatch')
    # Never execute the supplied zipapp. Rebuild to exclude extra entries or appended data.
    with zipfile.ZipFile(BytesIO(data)) as archive:
        require(archive.getinfo('manifest.json').file_size < 1024**2, 'Unexpected manifest size')
        manifest = json.loads(archive.read('manifest.json'))
        version = manifest.get('version') if isinstance(manifest, dict) else None
        require(isinstance(version, str) and re.fullmatch(package.VERSION, version),
                'Invalid installer version')
    with tempfile.TemporaryDirectory() as work:
        expected = package.build(Path(work) / 'reference.pyz', version)
    require(expected == digest, 'Rebuild the installer in this trusted checkout and environment')
    return data


def build(source, output, digest):
    require(os.geteuid() != 0, 'Build as a regular user')
    require(output.suffix == '.tar', 'Choose a new .tar file')
    files = {'ga1a.pyz': installer_bytes(source, digest), 'image.py': Path(__file__).read_bytes(),
             'IMAGE.md': (HERE / 'IMAGE.md').read_bytes()}
    files['SHA256SUMS'] = ''.join(
        f'{sha256(data).hexdigest()}  {name}\n' for name, data in files.items()).encode()
    with tempfile.NamedTemporaryFile(dir=output.parent) as temp:
        with tarfile.open(fileobj=temp, mode='w', format=tarfile.USTAR_FORMAT) as archive:
            folder = tarfile.TarInfo('opt/ga1a')
            folder.type, folder.mode = tarfile.DIRTYPE, 0o700
            archive.addfile(folder)
            for name, data in files.items():
                member = tarfile.TarInfo('opt/ga1a/' + name)
                member.size, member.mode = len(data), 0o600
                archive.addfile(member, BytesIO(data))
        temp.flush()
        os.fsync(temp.fileno())
        temp.seek(0)
        checksum = sha256(temp.read()).hexdigest()
        os.link(temp.name, output)
    return checksum


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest='command', required=True)
    if __package__:
        create = actions.add_parser('build')
        create.add_argument('installer', type=Path)
        create.add_argument('output', type=Path)
        create.add_argument('--sha256', required=True)
    actions.add_parser('check-host').add_argument('bsp', type=Path)
    actions.add_parser('check-target')
    args = cli.parse_args()
    try:
        require(sys.version_info >= (3, 10), 'Use Python 3.10 or later')
        require(os.geteuid() != 0, 'Run as a regular user')
        if args.command == 'build':
            print(build(args.installer, args.output, args.sha256), args.output)
            return
        if args.command == 'check-host':
            check_host(args.bsp)
        else:
            check_target()
        print(args.command, 'prerequisites passed')
    except (ValueError, KeyError, OSError, RuntimeError, zipfile.BadZipFile, zlib.error) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    main()
