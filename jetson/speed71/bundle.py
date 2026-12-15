"""Package paired requests from the original development suite and three new checks."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

from jetson.speed70.bundle import REFERENCE
from jetson.round16.trial16 import requests

HERE = Path(__file__).resolve().parent
FRESH = (
    ('blocks_used', 'Given nonnegative parcel sizes and a positive capacity, return the sum of the per-parcel ceiling divisions. Reject negative sizes and nonpositive capacity.'),
    ('first_label', 'Given an iterable of pairs of integer priorities and string labels, return the label of the first highest priority. Return None for no pairs. Visit the iterable once.'),
    ('open_spans', 'Given a sorted iterable of unique nonnegative integers, return the maximal consecutive ranges as half-open pairs. Raise ValueError on negative, duplicate or decreasing input.'),
)


def groups():
    jobs = []
    for i, (name, description) in zip((1,2,5), FRESH):
        ref = dict((r['case'], r) for r in map(json.loads, (REFERENCE/f'{i}.jsonl').read_text().splitlines()))
        group = []
        for task, edit in requests(i, False, True):
            row = ref[task[0]]
            expected = dict(sha256=row['sha256'], finish=row['finish'], route='edits' if edit else 'coding')
            assert expected['route'] == row['route']
            for key in ('prompt_n','predicted_n','draft_n','draft_n_accepted'):
                expected[key] = row['timings'].get(key)
            group.append(dict(task=task, expected=expected))
        prompt = f'Create a Python function named {name}. {description} Give one Python code block with type hints, a docstring and four unittest cases. No explanation.'
        group.append(dict(task=[name,prompt,768,None],expected=dict(route='coding',finish='stop',parsed=True)))
        jobs.append(group)
    return jobs


def build(out):
    out.mkdir(mode=0o700)
    (out/'tasks.json').write_text(json.dumps(groups()))
    for src in (HERE/'run', HERE/'build', HERE/'pair.py', Path('jetson/round11/compare.py'),
                Path('jetson/round12/isolate'),Path('jetson/boost.sha256')):
        shutil.copyfile(src, out/src.name)
    (out/'runtime.sha256').write_text(''.join(
        f'{sha256((Path("jetson")/src).read_bytes()).hexdigest()}  {src}\n'
        for src in ('qwen4','serve','bench.py','tune/monitor.py','profile.boost')))
    (out/'inputs.sha256').write_text(''.join(
        f'{sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(out.iterdir())))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
