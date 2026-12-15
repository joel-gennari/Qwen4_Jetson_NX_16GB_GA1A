"""Use the unchanged one-checkpoint Round 55 worker with the same Round 65 requests."""
from pathlib import Path
import hashlib
import shutil
import sys
import tempfile

from jetson.switch55.prepare import prepare
from .trial import build


def stage(root, group):
    prepare(root)
    with tempfile.TemporaryDirectory() as tmp:
        client = Path(tmp)/'client'
        build(client, group)
        for name in ('base.py','workflow.py','transport.py','short.py','clarification.py','issues.py','jobs.json'):
            shutil.copyfile(client/name, root/name)
        shutil.copyfile(client/'client.py', root/'inference.py')
    shutil.copyfile(Path(__file__).with_name('isolated_client.py'), root/'client.py')
    for name, old, new in (
            ('transport.py','127.0.0.1:8094/', '127.0.0.1:18094/'),
            ('short.py',"Path(Path('logs/latest').read_text().strip())",
             "Path(__file__).with_name('server.log')")):
        path = root/name
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError('Check staged transport')
        path.write_text(text.replace(old,new))
    manifest = root/'inputs.sha256'
    manifest.write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(root.iterdir()) if p != manifest))


if __name__ == '__main__':
    stage(Path(sys.argv[1]), sys.argv[2])
