#!/usr/bin/env python3
"""Set up a workstation or a provisioned Jetson from a trusted GA1A checkout."""
import argparse
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from ga1a_os import doctor  # noqa: E402
from tools import install_desktop  # noqa: E402


def confirm(question):
    return input(question+' [y/N] ').strip().casefold() in ('y', 'yes')


def previous(path, wrapper=False):
    """Only offer replacement for a recognised workstation launcher."""
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 4*1024**2
            or (os.name == 'posix' and info.st_uid != os.getuid())):
        raise ValueError('Refusing to replace a linked, oversized or unrelated launcher.')
    if wrapper:
        if path.read_bytes() != install_desktop.WIN:
            raise ValueError('Preserve the existing Windows wrapper and check your PATH.')
        return
    try:
        with zipfile.ZipFile(path) as bundle:
            if {'__main__.py', 'ga1a_os/desktop.py', 'ga1a_os/workspace.py'} <= set(bundle.namelist()):
                return
    except zipfile.BadZipFile:
        pass
    raise ValueError('An existing command is using this name. No files replaced.')


def workstation(home, check):
    print('GA1A workstation  ·  Connect to your Jetson over SSH')
    folder = home/'.local/bin'
    windows = os.name == 'nt'
    path = folder/('ga1a.pyz' if windows else 'ga1a')
    command = folder/('ga1a.cmd' if windows else 'ga1a')
    if folder.resolve() != folder:
        raise ValueError('Use an unlinked personal bin directory.')
    if windows and os.path.lexists(command):
        previous(command, wrapper=True)
    exists = os.path.lexists(path)
    if exists:
        previous(path)
    archive = install_desktop.archive()
    current = exists and path.read_bytes() == archive
    ready = current and command.is_file() and os.access(command, os.X_OK)
    if check:
        print('  Launcher    '+('Current' if ready else 'Update available' if exists else 'Not installed'))
        return doctor.run() or int(not ready)
    if not ready:
        if exists and not current:
            if not confirm('Update the GA1A launcher and keep a backup?'):
                print('Existing launcher unchanged.')
                return 1
            with tempfile.NamedTemporaryFile(dir=folder, prefix='ga1a-backup-', delete=False) as backup:
                backup.write(path.read_bytes())
            print('Previous launcher saved to', backup.name)
        install_desktop.install(folder, windows=windows, replace=exists)
    print('  Launcher    '+str(command))
    if shutil.which('ga1a') != str(command):
        print('  To use ga1a in this terminal, run')
        print('    '+('$env:Path = "$HOME\\.local\\bin;$env:Path"' if windows else
                      'export PATH="$HOME/.local/bin:$PATH"'))
        print('  For future terminals, put the launcher directory first on your user PATH.')
    # Exercise the actual bundle, even if another program named ga1a is on PATH.
    sys.stdout.flush()
    result = subprocess.run([sys.executable, '-IB', str(path), 'doctor'], timeout=25)
    if result.returncode:
        print('Launcher installed. Check SETUP.md and run ga1a doctor to retry.')
        return 1
    print('Ready. Run ga1a in a project or ga1a chat anywhere.')
    return 0


def jetson(home, check):
    print('GA1A Jetson  ·  Owner setup')
    root = home/'.local/share/ga1a-os'
    if os.path.lexists(root):
        print('Existing installation detected. Checking only. See ga1a_os/UPDATES.md for upgrades.')
        return doctor.run(local=True)
    if not (home/'qwen4/runs').is_dir():
        raise ValueError('Missing the boost72 runtime. Follow “Rebuilding on another Jetson” in SETUP.md '
                         'for the engine and separate model weights. No files installed.')
    install = ['/usr/bin/python3', '-IB', str(ROOT/'install-ga1a')]
    if check:
        return subprocess.run([*install, '--check']).returncode
    print('This checks the engine, installs owner tools and keeps the model loaded after startup.')
    if not confirm('Install GA1A for this account?'):
        return 1
    result = subprocess.run([*install, '--keep-loaded'])
    if result.returncode:
        return result.returncode
    if not confirm('Is the Jetson idle and ready to start GA1A now?'):
        print('Installed without starting. See SETUP.md when ready.')
        return 0
    control = ['/usr/bin/systemctl', '--user']
    subprocess.run([*control, 'daemon-reload'], check=True, timeout=30)
    subprocess.run([*control, 'start', 'ga1a-reference.service'], check=True, timeout=480)
    for _ in range(30):
        if (home/'.local/state/ga1a/access.json').is_file():
            break
        time.sleep(1)
    result = doctor.run(local=True)
    if not result:
        print('Ready. Run ~/.local/bin/ga1a here or run this setup on your computer.')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--check', action='store_true', help='check only, without installing or starting services')
    args = parser.parse_args()
    if sys.version_info < (3, 10) or (os.name == 'posix' and os.geteuid() == 0):
        parser.error('Run with Python 3.10+ as your own user, without sudo.')
    home = Path.home().resolve(strict=True)
    board = sys.platform == 'linux' and (Path('/etc/nv_tegra_release').exists()
            or os.path.lexists(home/'.local/share/ga1a-os'))
    try:
        return (jetson if board else workstation)(home, args.check)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print('Setup stopped.', error, file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print('Setup cancelled.')
        return 1


if __name__ == '__main__':
    sys.exit(main())
