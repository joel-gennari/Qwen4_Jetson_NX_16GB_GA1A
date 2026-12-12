"""Collect only the requested Direct arm on the no-DFlash2 server."""
import json
from pathlib import Path
import signal
import sys

from client import collect, deadline, read


def run(folder, pid, ubatch):
    signal.signal(signal.SIGALRM, deadline)
    identity = Path(f'/proc/{pid}/stat')
    since = identity.read_text().split()[21]
    props = read('props')
    if props.get('qwen4_depth_max') != 4 or props['default_generation_settings']['n_ctx'] != 32768:
        raise RuntimeError('Check context and library')
    flags = Path(f'/proc/{pid}/cmdline').read_bytes().decode().split('\0')
    if '-md' in flags or flags[flags.index('--spec-type')+1] != 'ngram-simple':
        raise RuntimeError('Unexpected draft model')
    if flags[len(flags)-flags[::-1].index('-ub')] != str(ubatch):
        raise RuntimeError('Wrong physical batch')
    jobs = json.loads(Path(__file__).with_name('requests.json').read_text())
    if [n for n,_ in jobs] != ['delay_refund','spare_keys_shelf']:
        raise ValueError('Wrong history')
    with (folder/'answers.private').open('x') as answers:
        for name, data in (jobs if ubatch == 1024 else jobs[-1:]):
            signal.alarm(240)
            answer, row = collect(folder/'server.log', name, data, True)
            signal.alarm(0)
            if identity.read_text().split()[21] != since:
                raise RuntimeError('Process changed')
            print(json.dumps(answer), file=answers, flush=True)
            print(json.dumps(dict(row,ubatch=ubatch,dflash=False)), flush=True)
    if read('health')['status'] != 'ok':
        raise RuntimeError('Server unhealthy')


if __name__ == '__main__':
    run(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))
