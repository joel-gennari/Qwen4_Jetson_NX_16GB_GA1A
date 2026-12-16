"""Prepare a new boost72 comparison with frozen controls and extra caller checks."""
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import sys

from jetson.speed71.bundle import groups as original

FRESH = (
    ('shelf_gaps', 'Given a strictly increasing list of integer shelf IDs, return the count of unused integer IDs between the endpoints. Empty and singleton lists yield zero. Reject duplicates or decreasing IDs.'),
    ('last_price', 'Given an iterable of (label, integer price) pairs and a wanted label, return the last strictly positive price with that label, or None if unavailable. Read the iterable only once.'),
    ('ticket_streak', 'Given a list of integer ticket numbers in arrival order, return the length of the longest contiguous run increasing by exactly two at each step. An empty list gives zero.'),
)
CALLERS = (
    ('labels.py defines def key(s): return s.strip().lower(). In client.py the call labels.key(" R ") must find the existing entry in {"r": 9}. A removes strip(). B keeps both operations.', 'B'),
    ('clock.py defines def bucket(n): return n // 4. In client.py bucket(-1) must remain -1 and bucket(4) must be 1. A uses divmod(n,4)[0]. B uses int(n/4).', 'A'),
    ('stockroom.py defines def restock(n): return max(0, 12-n). In cart.py restock(17) must be 0 and restock(2) must be 10. A uses abs(12-n). B returns 12-n if n<12 else 0.', 'B'),
)


def groups(fresh=FRESH):
    jobs = original()
    for group, (name, desc) in zip(jobs, fresh, strict=True):
        prompt = f'Create a Python function named {name}. {desc} Give one Python code block with type hints, a docstring and four unittest cases. No explanation.'
        group[-1]['task'] = [name, prompt, 768, None]
    return jobs


def build(out, gpu, digest, *, fresh=FRESH, callers=CALLERS, caller_limit=16):
    if not re.fullmatch('group84_[a-z0-9]+', gpu) or not re.fullmatch('[a-f0-9]{64}', digest):
        raise ValueError('Unexpected candidate')
    out.mkdir(mode=0o700)
    (out/'tasks.json').write_text(json.dumps(dict(jobs=groups(fresh), callers=callers, gpu=gpu, caller_limit=caller_limit)))
    for src in ('round11/compare.py','speed71/pair.py','speed84/trial.py','speed84/run'):
        shutil.copyfile(Path('jetson')/src, out/Path(src).name)
    (out/'runtime.sha256').write_text(''.join(
        f'{sha256((Path("jetson")/src).read_bytes()).hexdigest()}  {src}\n'
        for src in ('qwen4','serve','bench.py','tune/monitor.py','profile.boost72','boost72.sha256'))
        + f'{digest}  dot-experiment/{gpu}/full/candidate.so\n')
    (out/'inputs.sha256').write_text(''.join(
        f'{sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(out.iterdir())))


if __name__ == '__main__':
    build(Path(sys.argv[1]), *sys.argv[2:])
