"""Matched generation at depth four, comparing CUDA paths or selector confidence."""
from hashlib import sha256
from itertools import chain
import json
import inspect
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
# Runtime uses copies beside this client. Use the source directories for Mac analysis.
sys.path.extend(str(ROOT/d) for d in ('round11','round12','.'))
import compare
from pairs import ORDER, PAIRS, diagnostic, extra

DEFAULT = 'round11/t11'
FIVE = 'five12/five'
COMBINED = 'verify13/combined'
STACK = 'iq13/full'
PAIRED = 'down14/full'
REUSE = 'group15/full'
EXACT = ('kernel', 'combined', 'stack', 'paired', 'reuse')
CUTOFF = 0.35


def settings(mode, arm):
    if mode == 'kernel':
        return (DEFAULT if arm == 'A' else FIVE), None
    if mode == 'combined':
        return (FIVE if arm == 'A' else COMBINED), None
    if mode == 'stack':
        return (FIVE if arm == 'A' else STACK), None
    if mode == 'paired':
        return (STACK if arm == 'A' else PAIRED), None
    if mode == 'reuse':
        return (STACK if arm == 'A' else REUSE), None
    if mode == 'confidence':
        return FIVE, (None if arm == 'A' else CUTOFF)
    raise ValueError('Unknown trial mode')


def cases(pair):
    old, fresh = pair
    return chain(compare.suite([old]), extra(fresh))


def signature(row):
    t = row['timings']
    return (row['case'], row['route'], row['sha256'], row['finish'], row['correct'],
            row.get('reference_ast'), row.get('syntax'), t['predicted_n'], t['prompt_n'],
            t.get('draft_n',0), t.get('draft_n_accepted',0))


def trial(out, index):
    from bench import generate
    from coding import syntax
    from edits import match_code
    mode = (out/'mode').read_text().strip()
    arm, pair = ORDER[index]
    gpu, cutoff = settings(mode, arm)
    paired = {}
    if mode in EXACT and index%2:
        rows = (out/f'{index-1}.jsonl').read_text().splitlines()
        paired = {r['case']: signature(r) for r in map(json.loads, rows)}

    def measure(log, keys):
        for task, expected in cases(keys):
            before = log.stat().st_size
            row = generate(18094, task, 0)
            with log.open('rb') as stream:
                stream.seek(before)
                routes = [line.split(b'qwen4_route=')[1].split()[0].decode()
                          for line in stream if b'qwen4_route=' in line]
            route = 'edits' if expected else 'coding'
            if routes != [route] or row['timings']['cache_n'] or row['finish'] not in ('stop','length'):
                raise ValueError('Unexpected route, cache or stop')
            answer = row.pop('answer')
            row.update(route=route, sha256=sha256(answer.encode()).hexdigest(),
                       arm=arm, gpu=gpu, depth=4, min_prob=cutoff)
            if expected:
                row['reference_ast'] = match_code(answer,expected)
            elif task[3] is None:
                row['syntax'] = syntax(answer)
            row['diagnostic'] = diagnostic(row, answer)
            print(json.dumps(row),flush=True)
            if mode in EXACT and index%2 and signature(row) != paired[row['case']]:
                raise ValueError('CUDA parity failure on '+row['case'])

    compare.trial(out, index, schedule=ORDER, libraries={arm:gpu}, measure=measure,
                  depth=4, min_prob=cutoff)


if __name__ == '__main__':
    if (Path(compare.__file__).resolve().parent != Path(__file__).resolve().parent
            or not {'depth','min_prob'} <= set(inspect.signature(compare.trial).parameters)):
        raise RuntimeError('Copy the current round11 compare.py alongside this client')
    if sys.argv[1:] == ['--preflight']:
        if sum(1 for pair in PAIRS for _ in cases(pair)) != 18:
            raise RuntimeError('Unexpected task count')
    else:
        trial(Path(sys.argv[1]).resolve(), int(sys.argv[2]))
