"""Run on the isolated Jetson beside the unchanged Round 25 client."""
import json
from pathlib import Path
import signal
import sys

if __package__:
    from quality.direct25 import client
else:
    import client


def schedule(jobs, width):
    for penalty, group in [(1.5, jobs), (0, jobs[:3] if width == 4 else [])]:
        for i, (name, data) in enumerate(group):
            modes = ('direct', 'coding', 'edits')
            for mode in modes[::-1] if i % 2 else modes:
                payload = dict(data, presence_penalty=penalty)
                if mode == 'coding':
                    payload['qwen4_mode'] = 'coding'
                yield name, mode, payload


def main(width, log, pid):
    signal.signal(signal.SIGALRM, client.deadline)
    proc = Path(f'/proc/{pid}')
    since = (proc/'stat').read_text().split()[21]
    cmd = (proc/'cmdline').read_bytes().decode().split('\0')
    props = client.read('props')
    if (cmd[cmd.index('--spec-draft-n-max')+1] != str(width)
            or props.get('qwen4_depth_max') != 4
            or props['default_generation_settings']['n_ctx'] != 32768):
        raise RuntimeError('Check startup options')
    jobs = json.loads(Path(__file__).with_name('requests.json').read_text())
    with (log.parent/'answers.private').open('x') as answers, (log.parent/'tokens.private').open('x') as tokens:
        for name, mode, data in schedule(jobs, width):
            signal.alarm(240)
            answer, row = client.collect(log, name, data, mode == 'direct')
            if row['route'] != ('coding' if mode == 'coding' else 'edits'):
                raise RuntimeError('Unexpected route')
            if mode == 'coding' and row['peak'] != width:
                raise RuntimeError('Unexpected verification width')
            with client.request('tokenize', dict(content=answer, add_special=False)) as response:
                ids = json.load(response)['tokens']
            signal.alarm(0)
            if (proc/'stat').read_text().split()[21] != since:
                raise RuntimeError('Process changed')
            row.update(width=width, mode=mode, penalty=data['presence_penalty'], visible=len(ids))
            print(json.dumps(ids), file=tokens, flush=True)
            print(json.dumps(answer), file=answers, flush=True)
            print(json.dumps(row), flush=True)
    if client.read('health')['status'] != 'ok':
        raise RuntimeError('Server unhealthy')


if __name__ == '__main__':
    main(int(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
