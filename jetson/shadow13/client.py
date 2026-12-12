"""One diagnostic pass. Do not use its timings as a benchmark."""
import inspect
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FIELDS = ('proposed','checked','recovered','lost','neither','lost_prefix','invalid','accepted')


def parse(lines, timings):
    counts = dict.fromkeys(FIELDS,0)
    rounds = 0
    routes = []
    for line in lines:
        if b'qwen4_route=' in line:
            routes.append(line.split(b'qwen4_route=')[1].split()[0])
        if b'q4_shadow ' not in line:
            continue
        data = list(map(int,line.split(b'q4_shadow ')[1].split()))
        width, checked, won, lost, neither, prefix, invalid, accepted = data
        if (min(data) < 0 or invalid or not 1 <= checked <= width <= 4 or
                won+lost+neither > 1 or accepted > width or
                prefix != (accepted-checked+1 if lost else 0) or
                (lost and not prefix) or ((won or neither) and checked != accepted+1)):
            raise ValueError('Invalid selector, sampler, history or counters')
        for key, value in zip(FIELDS,data):
            counts[key] += value
        rounds += 1
    if (not rounds or routes != [b'coding'] or timings['cache_n'] or
            counts['proposed'] != timings['draft_n'] or counts['accepted'] != timings['draft_n_accepted']):
        raise ValueError('Route, cache or accounting mismatch')
    return dict(rounds=rounds, **counts)


def measure(log, tasks):
    from bench import generate
    for task in tasks:
        before = log.stat().st_size
        try:
            row = generate(18094,task,0)
        except Exception:
            raise RuntimeError('Synthetic generation failed') from None
        if row['finish'] != 'stop':
            raise ValueError('Incomplete answer')
        with log.open('rb') as stream:
            stream.seek(before)
            counts = parse(stream,row['timings'])
        print(json.dumps(dict(case=task[0], **counts)),flush=True)


if __name__ == '__main__':
    import compare
    import pairs
    if (any(Path(m.__file__).resolve().parent != HERE for m in (compare,pairs)) or
            'common' not in inspect.signature(compare.trial).parameters):
        raise RuntimeError('Copy current compare.py and pairs.py alongside client.py')
    tasks = []
    for old, new in pairs.PAIRS:
        tasks.extend([list(compare.suite([old]))[-1][0],next(pairs.extra(new))[0]])
    if len(tasks) != 6 or any(t[2] != 1536 for t in tasks):
        raise RuntimeError('Expected six long coding tasks')
    if sys.argv[1:] != ['--preflight']:
        compare.trial(Path(sys.argv[1]).resolve(),0,schedule=[('B',tasks)],
                      libraries={'B':'five12/five'},measure=measure,depth=4,common=HERE/'lib')
