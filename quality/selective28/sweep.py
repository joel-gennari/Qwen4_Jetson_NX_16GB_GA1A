"""Run alongside Round 25's streaming client in the private job directory."""
import json
from pathlib import Path
import re
import signal
import sys

if __package__:
    from quality.direct25 import client
else:
    import client

MODES = {'automatic': -1, 'answer': -2, 'reasoning': -3, 'direct': 0}
TASKS = ('delay_refund', 'basins', 'slow_lane', 'spare_keys_shelf')


def schedule(jobs):
    if tuple(name for name, _ in jobs) != TASKS:
        raise ValueError('Changed task order')
    for i, (name, data) in enumerate(jobs):
        for mode in reversed(MODES) if i % 2 else MODES:
            if mode in ('answer', 'reasoning'):
                yield name, mode, dict(data, qwen4_phase=mode)
            else:
                yield name, mode, data


def check(row):
    mode = row['mode']
    if (row['phase_id'] != MODES[mode] or row['closes'] != 1 or not 0 < row['boundary'] < row['tokens']
            or row['route'] != 'edits' or not row['observed'] or row['cached'] or row['budget'] != 512
            or row['direct'] != (mode == 'direct') or (row['trim'] and mode != 'answer')):
        raise ValueError('Invalid phase or request')
    for phase in ('before', 'after'):
        counts = row[phase]
        on = mode == 'automatic' or mode == ('answer' if phase == 'before' else 'reasoning')
        if (not 0 <= counts['accepted'] <= counts['proposed'] or counts['rounds'] < 0 or
                (on and (not counts['proposed'] or not counts['rounds'])) or
                (not on and any(counts.values()))):
            raise ValueError('Invalid phase activity')
        for key in counts:
            if row['before'][key] + row['after'][key] != row[key]:
                raise ValueError('Counter mismatch')


def measure(row, mode, lines):
    group, = re.findall(rb'phase_id=(-?\d+) closes=(\d+) boundary=(\d+) trim=(\d+) before=(\d+),(\d+),(\d+)', lines)
    phase_id, closes, boundary, trim, rounds, proposed, accepted = map(int, group)
    before = dict(rounds=rounds, proposed=proposed, accepted=accepted)
    after = {key: row[key] - value for key, value in before.items()}
    row.update(mode=mode, phase_id=phase_id, closes=closes, boundary=boundary, trim=trim,
               before=before, after=after)
    check(row)


def main(log, pid):
    signal.signal(signal.SIGALRM, client.deadline)
    proc = Path(f'/proc/{pid}')
    since = (proc/'stat').read_text().split()[21]
    cmd = (proc/'cmdline').read_bytes().decode().split('\0')
    props = client.read('props')
    with client.request('tokenize', dict(content='</think>', parse_special=True, add_special=False)) as reply:
        if json.load(reply)['tokens'] != [248069]:
            raise RuntimeError('Wrong tokenizer')
    if (props['default_generation_settings']['n_ctx'] != 32768 or props.get('qwen4_depth_max') != 4
            or any(cmd[-cmd[::-1].index(flag)] != value for flag, value in
                   [('-b', '1024'), ('-ub', '1024'), ('--spec-draft-n-max', '4')])):
        raise RuntimeError('Check startup options')
    jobs = json.loads(Path(__file__).with_name('requests.json').read_text())
    with (log.parent/'answers.private').open('x') as answers:
        for name, mode, data in schedule(jobs):
            signal.alarm(240)
            offset = log.stat().st_size
            answer, row = client.collect(log, name, data, mode == 'direct')
            with log.open('rb') as stream:
                stream.seek(offset)
                measure(row, mode, stream.read())
            if (proc/'stat').read_text().split()[21] != since or '</think>' in answer or '<think>' in answer:
                raise RuntimeError('Unexpected process or delimiters')
            signal.alarm(0)
            print(json.dumps(answer), file=answers, flush=True)
            print(json.dumps(row), flush=True)
    if client.read('health')['status'] != 'ok':
        raise RuntimeError('Server unhealthy')


if __name__ == '__main__':
    main(Path(sys.argv[1]), int(sys.argv[2]))
