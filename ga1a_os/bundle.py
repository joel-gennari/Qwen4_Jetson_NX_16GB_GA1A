"""Prepare a private directory for one guarded trace on the qualified device."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

from jetson.speed71.bundle import groups
from ga1a_os.baseline import report


def build(out):
    report()
    jobs = [job for group in groups() for job in group]
    long = [j for j in jobs if j['task'][2] == 1536]
    edits = [j for j in jobs if j['expected']['route'] == 'edits']
    if len(long) != 6 or long[0]['task'][0] != 'stock' or len(edits) != 3:
        raise ValueError('Changed benchmark schedule')
    out.mkdir(mode=0o700)
    (out/'tasks.json').write_text(json.dumps(long + edits))
    for src in ('ga1a_os/run', 'ga1a_os/capture.py', 'ga1a_os/trace.py', 'jetson/round11/compare.py'):
        shutil.copyfile(src, out/Path(src).name)
    shutil.copyfile('quality/snapshot52/client.py', out/'long_client.py')
    (out/'runtime.sha256').write_text(''.join(
        f'{sha256((Path("jetson")/p).read_bytes()).hexdigest()}  {p}\n' for p in
        ('profile.boost72','boost72.sha256','tune/monitor.py','bench.py','qwen4','serve')))
    (out/'inputs.sha256').write_text(''.join(
        f'{sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in sorted(out.iterdir())))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
