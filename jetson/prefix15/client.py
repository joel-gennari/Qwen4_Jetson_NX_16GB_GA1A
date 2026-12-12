"""Validate six unchanged responses and emit aggregate prefix opportunities only."""
from hashlib import sha256
import inspect
import json
from pathlib import Path
import runpy
import signal
import sys
import tempfile

HERE = Path(__file__).resolve().parent
GPU = 'group15/full'
path = HERE.parent/'shadow13/client.py'
if sha256(path.read_bytes()).hexdigest() != '26a2de457a89254c51a35d3178e12d271d5b68db47b2cdd44699734738601bfe':
    raise ValueError('Verify shadow13 parser')
parse_shadow = runpy.run_path(str(path))['parse']
reference = HERE.parent/'reuse13/reference.json'
if not reference.exists():
    reference = HERE.parents[1]/'dot-experiment/reuse13/reference.json'
if sha256(reference.read_bytes()).hexdigest() != '51bcd01d307f7326d37f2dca380122e7d5b151a7f5f64867b9e8ffdd72b79a04':
    raise ValueError('Verify depth-four reference')
REF = json.loads(reference.read_text())


def parse(lines, t):
    row = parse_shadow(lines,t)
    elapsed = [int(line.split(b'q4_prefix_ns ')[1]) for line in lines if b'q4_prefix_ns ' in line]
    if (len(elapsed) != row['rounds'] or min(elapsed) <= 0 or
            t['draft_n'] != 4*row['rounds'] or
            t['predicted_n'] != 1 + row['rounds'] + row['accepted']):
        raise ValueError('Missing timings or partial rounds')
    ns = sum(elapsed)
    generation_ns = round(t['predicted_ms']*1e6)
    if generation_ns <= ns:
        raise ValueError('Invalid time budget')
    return dict(**row,tokens=t['predicted_n'],scoring_ns=ns,generation_ns=generation_ns)


def summarize(records):
    if [r['case'] for r in records] != list(REF):
        raise ValueError('Incomplete or reordered tasks')
    result = {}
    for offset,key in enumerate(('original','fresh')):
        rows = records[offset::2]
        counts = {name:sum(r[name] for r in rows) for name in
                  ('rounds','tokens','recovered','lost_prefix','scoring_ns','generation_ns')}
        net = counts['recovered']-counts['lost_prefix']
        n,cost = counts['tokens'],counts['scoring_ns']
        base = min(counts['generation_ns']-cost,20_000_000*n)
        # Instrumentation delays cannot make the cutoff easier than a 50 t/s test.
        numerator,denominator = (n+net)*base,n*(base+cost)
        result[key] = dict(**counts,base_ns=base,net_positions=net,
                           net_pct=round(100*(numerator/denominator-1),4),
                           eligible=100*numerator >= 101*denominator)
    return dict(summary=result,eligible=all(r['eligible'] for r in result.values()))


def measure(log,tasks):
    from bench import generate
    rows = []
    for task in tasks:
        before = log.stat().st_size
        try:
            row = generate(18094,task,0)
        except Exception:
            raise RuntimeError('Synthetic request failed') from None
        t,ref = row['timings'],REF[task[0]]
        if (row['finish'] != 'stop' or sha256(row['answer'].encode()).hexdigest()!=ref['sha256']
                or any(t[k]!=v for k,v in ref.items() if k!='sha256')):
            raise ValueError('Depth-four parity failure')
        del row
        with log.open('rb') as stream:
            stream.seek(before)
            rows.append(dict(case=task[0],**parse(stream.readlines(),t)))
    result = summarize(rows)
    for row in rows+[result]:
        print(json.dumps(row),flush=True)


if __name__ == '__main__':
    import compare
    import pairs
    if (any(Path(m.__file__).resolve().parent != HERE for m in (compare,pairs))
            or 'common' not in inspect.signature(compare.trial).parameters):
        raise ValueError('Copy current compare.py and pairs.py alongside this client')
    tasks = []
    for old,new in pairs.PAIRS:
        tasks.extend([list(compare.suite([old]))[-1][0], next(pairs.extra(new))[0]])
    if [t[0] for t in tasks] != list(REF) or any(t[2]!=1536 for t in tasks):
        raise ValueError('Check six coding tasks')
    if sys.argv[1:] == ['--preflight']:
        sys.exit(0)
    if sys.argv[1:] != ['--model']:
        raise ValueError('Unknown mode')
    def interrupt(*_):
        raise SystemExit(130)
    signal.signal(signal.SIGTERM,interrupt)
    with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
        compare.trial(Path(tmp),0,schedule=[('B',tasks)],libraries={'B':GPU},
                      measure=measure,depth=4,common=HERE/'lib')
