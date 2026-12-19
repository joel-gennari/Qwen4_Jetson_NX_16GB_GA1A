"""Switch two pre-staged private ISTA add-ons on an idle reference board."""
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile


def release(root, name):
    if not re.fullmatch(r'r[0-9]+[a-z]?', name):
        raise ValueError('Expected a staged revision directory')
    path = root/name
    if path.resolve(strict=True) != path or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise ValueError('Expected a private, unlinked installation')
    subprocess.run(['sha256sum','--quiet','-c','manifest.sha256'],cwd=path,check=True)
    return path


def activate(root, unit, target):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        link = Path(tmp)/'next'
        link.symlink_to(target.name)
        link.replace(root/'current')
    with tempfile.TemporaryDirectory(dir=unit.parent) as tmp:
        staged = Path(tmp)/unit.name
        staged.write_bytes((target/'ga1a_os'/unit.name).read_bytes())
        staged.chmod(0o600)
        staged.replace(unit)
    subprocess.run(['systemctl','--user','daemon-reload'],check=True)
    subprocess.run(['systemctl','--user','reset-failed',unit.name],check=False)
    subprocess.run(['systemctl','--user','start',unit.name],check=True)
    subprocess.run([sys.executable,'-IB','ga1a_os/ista_resident.py','status'],cwd=target,check=True)


def switch(old, new):
    root = Path.home()/'.local/share/ga1a-ista'
    current = root/'current'
    before, after = release(root,old), release(root,new)
    if before == after or not current.is_symlink() or current.resolve(strict=True) != before:
        raise ValueError('Unexpected active installation')
    sys.path.insert(0,str(Path.home()/'.local/share/ga1a-os/current'))
    import ga1a_os
    ga1a_os.__path__.insert(0,str(before/'ga1a_os'))
    from ga1a_os import ista_resident as owner
    unit = Path.home()/'.config/systemd/user'/owner.UNIT
    if unit.is_symlink() or unit.read_bytes() != (before/'ga1a_os'/unit.name).read_bytes():
        raise ValueError('Unexpected owner unit')
    owner.h.check_board()
    with owner.lock(owner.h.STATE/owner.SWITCH):
        if current.resolve(strict=True) != before:
            raise ValueError('Owner changed')
        owner.stop_idle()
        try:
            activate(root,unit,after)
        except BaseException:
            owner.unit('stop')
            activate(root,unit,before)
            raise


if __name__=='__main__':
    signal.signal(signal.SIGHUP,signal.SIG_IGN)
    os.umask(0o077)
    switch(*sys.argv[1:])
