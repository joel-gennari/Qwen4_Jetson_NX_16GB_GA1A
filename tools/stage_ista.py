"""Build the private reference-board ISTA add-on. Does not start or stop services."""
import hashlib
import io
from pathlib import Path
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
FILES = ('ga1a_os/ga1a-ista.service', 'ga1a_os/ista_resident.py', 'ga1a_os/ista_guard.py',
         'ga1a_os/ista_gateway.py', 'ga1a_os/ista_harness.py', 'ga1a_os/ista_session.py',
         'ga1a_os/project.py', 'ga1a_os/workspace.py', 'ga1a_os/terminal.py',
         'chat/specialists.py', 'chat/request_usage.py')


def archive(stream):
    data = {name: (ROOT/name).read_bytes() for name in FILES}
    data['manifest.sha256'] = ''.join(f'{hashlib.sha256(body).hexdigest()}  {name}\n'
                                      for name, body in data.items()).encode()
    with tarfile.open(fileobj=stream, mode='w|') as out:
        for name, body in data.items():
            member = tarfile.TarInfo(name)
            member.mode = 0o600
            member.size = len(body)
            out.addfile(member, io.BytesIO(body))


if __name__ == '__main__':
    if sys.stdout.isatty():
        sys.exit('Pipe this archive to a fresh private staging directory.')
    archive(sys.stdout.buffer)
