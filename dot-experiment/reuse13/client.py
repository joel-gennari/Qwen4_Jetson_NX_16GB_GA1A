"""Graph replay check and aggregate route counts only. No timing claims."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
GPU = 'reuse13/instrumented'
REFERENCE = json.loads((HERE/'reference.json').read_text())
GROUPS = ('iq2_xxs','iq2_xs','iq2_s')
LAYOUT = (8,24,8)
LAYERS = sum(LAYOUT)


def smoke():
    result = subprocess.run([HERE.parent/'dot-experiment'/GPU/'smoke'],capture_output=True,check=True)
    if (result.stdout.splitlines() != [f'q4_reuse13 2 1 {x}'.encode() for x in (40,8,24,-1)] or
            result.stderr.splitlines() != [b'q4_reuse13_capture']):
        raise ValueError('Failed CUDA graph replay')
    print('One capture, four replay counts verified')


def check_response(row):
    t = row['timings']
    ref = REFERENCE[row['case']]
    if (row['finish'] != 'stop' or t['cache_n'] or
            sha256(row['answer'].encode()).hexdigest() != ref['sha256'] or
            any(t[k] != v for k,v in ref.items() if k != 'sha256') or
            t['draft_n'] % 4 or t['predicted_n'] != 1 + t['draft_n_accepted'] + t['draft_n']//4):
        raise ValueError('Depth-four reference mismatch')
    return t['draft_n']//4


def parse(raw, rounds):
    if re.findall(rb'qwen4_route=(\w+)',raw) != [b'coding']:
        raise ValueError('Unexpected route')
    captures = raw.count(b'q4_reuse13_capture\n')
    matches = re.findall(rb'q4_reuse13 ([012]) ([01]) (-?\d+)\n',raw)
    if (rounds <= 0 or len(matches) != LAYERS * rounds or
            raw.count(b'q4_reuse13') != len(matches)+captures):
        raise ValueError('Incomplete device or capture count')
    hist = {name:Counter() for name in GROUPS}
    graphed = 0
    for group, graph, value in matches:
        if not 8 <= int(value) <= 40:
            raise ValueError('Invalid, skipped or repeated route within a token')
        hist[GROUPS[int(group)]][int(value)] += 1
        graphed += int(graph)
    if graphed <= captures or not all(hist.values()):
        raise ValueError('Missing graph replay or down path')
    if any(sum(h.values()) != n*rounds for n,h in zip(LAYOUT,hist.values())):
        raise ValueError('Unexpected per-format layer counts')
    return dict(rounds=rounds, captured_nodes=captures, graph_executions=graphed, histogram=hist)


def summarize(records):
    if [r['case'] for r in records] != list(REFERENCE):
        raise ValueError('Incomplete or reordered suite')
    summary = {}
    for offset,key in enumerate(('original','fresh')):
        selected = records[offset::2]
        hist = Counter()
        for r in selected:
            counts = [r['histogram'][name] for name in GROUPS]
            for n,h in zip(LAYOUT,counts):
                if sum(h.values()) != n*r['rounds']:
                    raise ValueError('Layer layout changed')
                hist.update(h)
        n = sum(hist.values())
        total = sum(int(k)*v for k,v in hist.items())
        summary[key] = dict(observations=n,mean_distinct=round(total/n,4),eligible=total <= 28*n)
    return dict(summary=summary,eligible=all(item['eligible'] for item in summary.values()))


def measure(log, tasks):
    from bench import generate
    records = []
    for task in tasks:
        start = log.stat().st_size
        try:
            row = generate(18094,task,0)
        except Exception:
            raise RuntimeError('Synthetic request failed') from None
        rounds = check_response(row)
        del row
        with log.open('rb') as stream:
            stream.seek(start)
            data = parse(stream.read(),rounds)
        records.append(dict(case=task[0],**data))
    result = summarize(records)
    for r in records+[result]:
        print(json.dumps(r,sort_keys=True),flush=True)


def main(mode):
    if mode == '--smoke':
        smoke()
        return
    import compare
    import pairs
    if any(Path(m.__file__).resolve().parent != HERE for m in (compare,pairs)):
        raise ValueError('Copy current compare.py and pairs.py')
    tasks = []
    for old,new in pairs.PAIRS:
        tasks.extend([list(compare.suite([old]))[-1][0], next(pairs.extra(new))[0]])
    if [t[0] for t in tasks] != list(REFERENCE) or any(t[2] != 1536 for t in tasks):
        raise ValueError('Check long synthetic cases')
    if mode == '--preflight':
        return
    if mode != '--model':
        raise ValueError('Unknown mode')
    def interrupt(*_):
        raise SystemExit(130)
    signal.signal(signal.SIGTERM,interrupt)
    with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
        compare.trial(Path(tmp),0,schedule=[('B',tasks)],libraries={'B':GPU},measure=measure,depth=4)


if __name__ == '__main__':
    main(sys.argv[1])
