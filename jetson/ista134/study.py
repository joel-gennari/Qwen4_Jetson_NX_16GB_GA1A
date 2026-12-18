"""Detached diagnostics, single verified owner and one monitored server at a time."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ga1a_os import headless
import peer
import trial


def workload(stage, jobs, penalty=1.5):
    def run(model, out):
        private = out/stage
        private.mkdir(mode=0o700)
        for job in jobs:
            prompt = job['prompt']
            result = trial.ask(model, [trial.user(prompt)], private/(job['name']+'.private'),
                               penalty=penalty)
            trial.require(result['tokens'] <= 2048, 'Unexpected long task')
            trial.record(dict(arm=stage, name=job['name'], penalty=penalty,
                              prompt_sha256=sha256(prompt.encode()).hexdigest(), **result))
        return len(jobs)
    return run


def compare(folder, check, out, jobs):
    for label, mapping in [('gpu8', ()), ('mapped8', trial.MAP)]:
        stats = trial.launch(folder, check, out, label, 128, 1, workload(label, jobs),
                             context=8192, mapping=mapping)
        trial.require(stats['saves'] > 0 and stats['restores'] == 0, 'Expected cold splits')
        target, draft = stats['cuda_mib']
        expected = 10359.55 if mapping else 10359.55 + 962
        trial.require(abs(target-expected) < 0.1 and draft == 400.71, 'Verify placement')


def validation(folder, check, out):
    fresh = json.loads((out/'fresh.json').read_text())
    trial.require(len(fresh) == 6, 'Missing validation tasks')
    control = (peer.ROOT/peer.LONG_ROUTER, trial.PIN)
    candidate = (peer.ROOT/'ista134d/candidate/libllama-server-impl.so',
                 '68777b893447df3a6637e03aed063523b9b5cf8df82f3629ce72e9f1d9b834b1')
    trial.launch(folder, check, out, 'before', 512, 2, workload('before', fresh), control)

    def confirm(model, directory):
        count = workload('after', fresh, 0.0)(model, directory)
        for index in range(3):
            count += trial.trace(index, True)(model,directory)
        return count+trial.capacity(model)

    trial.launch(folder, check, out, 'after', 512, 2, confirm, candidate)


def main(out, stage):
    with peer.pause_owner(headless) as (folder, check):
        if stage == 'split':
            stats = trial.launch(folder, check, out, stage, 128, 1, trial.repairs)
            trial.require(stats['saves'] > 0 and stats['restores'] == 0, 'Expected cold splits')
        elif stage == 'validate':
            validation(folder, check, out)
        elif stage == 'transfer':
            router = trial.build(out)
            jobs = json.loads((out/'tasks.json').read_text())
            info = trial.launch(folder, check, out, stage, 512, 2, workload(stage, jobs, 0.0), router)
            trial.require(info['saves'] == info['restores'] == 0, 'Short checkpoints')
        elif stage == 'interaction':
            jobs = json.loads((out/'traded.json').read_text())
            info = trial.launch(folder, check, out, 'interaction', 128, 1,
                                workload('interaction', jobs, 0.0))
            trial.require(info['saves'] > 0 and info['restores'] == 0, 'Expected cold splits')
        elif stage in ('placement', 'screen'):
            jobs = json.loads((out/'traded.json').read_text())
            compare(folder, check, out, jobs)
            if stage == 'screen':
                router = (peer.ROOT/peer.LONG_ROUTER, trial.PIN)
                guidance = json.loads((out/'derive.json').read_text())
                def screen(model, directory):
                    zero = workload('zero', jobs, 0.0)(model, directory)
                    return zero + workload('derive', guidance)(model, directory)
                trial.launch(folder, check, out, 'screen', 512, 2, screen, router)
        else:
            raise ValueError('Unknown stage')
    trial.record(dict(restored=True))


if __name__ == '__main__':
    main(Path(sys.argv[1]), sys.argv[2])
