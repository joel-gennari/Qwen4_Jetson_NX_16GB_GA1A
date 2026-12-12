"""One complete depth-four stock request. Keep only parity and aggregate counts."""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import signal
import sys
import tempfile

HERE = Path(__file__).resolve().parent
GPU = 'count15/instrumented'
NAMES = ('pair_routes','reuse_down','plan14','grouped15')


def reference():
    root = HERE.parent/'reuse13'
    for name,expected in [('client.py','959afd4299140c8c53d4f1f7d61607328748925ad98896b3afa2beb5036a1c50'),
                          ('reference.json','51bcd01d307f7326d37f2dca380122e7d5b151a7f5f64867b9e8ffdd72b79a04')]:
        if sha256((root/name).read_bytes()).hexdigest() != expected:
            raise ValueError('Recheck stock reference')
    return runpy.run_path(str(root/'client.py'))['check_response']


def parse(raw, rounds):
    if rounds <= 0 or re.findall(rb'qwen4_route=(\w+)',raw) != [b'coding']:
        raise ValueError('Unexpected rounds or routing')
    device = re.findall(rb'q4_entry15 ([0-3]) (\d+)\n',raw)
    host = re.findall(rb'q4_host15 (pair_routes|plan14)\n',raw)
    if raw.count(b'q4_entry15') != len(device) or raw.count(b'q4_host15') != len(host):
        raise ValueError('Corrupted markers')
    seen = {name:[] for name in NAMES}
    for index,serial in device:
        seen[NAMES[int(index)]].append(int(serial))
    counts = {k:len(v) for k,v in seen.items()}
    expected = {k:n*rounds for k,n in zip(NAMES,(24,24,32,32))}
    submits = {name:host.count(name.encode()) for name in NAMES[::2]}
    contiguous = all(v and sorted(v) == list(range(min(v),min(v)+len(v))) for v in seen.values())
    replay = all(0 < n < counts[k] for k,n in submits.items())
    return dict(rounds=rounds, expected=expected, entries=counts, host_calls=submits,
                contiguous=bool(contiguous), replay=replay, passed=bool(contiguous and replay and counts==expected))


def measure(log, tasks):
    from bench import generate
    check = reference()
    start = log.stat().st_size
    try:
        row = generate(18094,tasks[0],0)
    except Exception:
        raise RuntimeError('Synthetic stock request failed') from None
    if row['case'] != 'stock':
        raise ValueError('Unexpected case')
    rounds = check(row)
    del row
    with log.open('rb') as stream:
        stream.seek(start)
        result = parse(stream.read(),rounds)
    print(json.dumps(dict(case='stock',reference_match=True,**result),sort_keys=True),flush=True)
    if not result['passed']:
        raise ValueError('Kernel entry counts, serials or replay did not match')


def main(mode):
    import compare
    if Path(compare.__file__).resolve().parent != HERE:
        raise ValueError('Copy current compare.py')
    reference()
    task = list(compare.suite(['stock']))[-1][0]
    if task[0] != 'stock' or task[2] != 1536:
        raise ValueError('Unexpected stock task')
    if mode == '--preflight':
        return
    if mode != '--model':
        raise ValueError('Unexpected mode')
    def interrupt(*_):
        raise SystemExit(130)
    signal.signal(signal.SIGTERM,interrupt)
    with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
        compare.trial(Path(tmp),0,schedule=[('B',[task])],libraries={'B':GPU},measure=measure,depth=4)


if __name__ == '__main__':
    main(sys.argv[1])
