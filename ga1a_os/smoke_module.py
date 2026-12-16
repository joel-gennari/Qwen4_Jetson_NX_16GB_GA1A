#!/usr/bin/env python3
"""Exercise the standalone manager CLI on one small synthetic input."""
import argparse
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys


def invoke(state, *args):
    tool = Path(__file__).resolve().with_name('manager.py')
    return subprocess.run([sys.executable, '-B', str(tool), '--state', str(state), *args],
                          capture_output=True, timeout=15, text=True)


def smoke(root):
    root = root.resolve()
    if os.geteuid() == 0 or any((p / '.git').exists() for p in root.parents):
        raise ValueError('use a fresh private directory outside Git without root')
    root.mkdir(mode=0o700)
    state = root / 'state'
    src, dst = root / 'sample.txt', root / 'copy.gz'
    sample = b'GA1A disposable module example\n' * 32
    src.write_bytes(sample)
    counts = dict(cli_calls=0, denials=0, verified_files=0)

    def call(*args, deny=False):
        result = invoke(state, *args)
        counts['cli_calls'] += 1
        if deny and result.returncode == 1 and 'error' in json.loads(result.stderr):
            counts['denials'] += 1
            return
        if deny or result.returncode:
            raise RuntimeError(f"unexpected CLI result in {args[0]} at step {counts['cli_calls']}")
        return json.loads(result.stdout)

    call('add', 'gzip')
    call('approve', src, dst, deny=True)
    call('enable', 'gzip')
    job = call('approve', src, dst)['job']['id']
    call('cancel', job)
    call('run', job, deny=True)
    job = call('approve', src, dst)['job']['id']
    call('disable', 'gzip')
    call('enable', 'gzip')
    call('run', job, deny=True)
    job = call('approve', src, dst)['job']['id']
    call('run', job)
    call('run', job, deny=True)
    if call('status')['job']['status'] != 'complete':
        raise RuntimeError('completion not durable')
    if call('remove', 'gzip')['access'] != 'absent':
        raise RuntimeError('removal failed')
    if src.read_bytes() != sample or gzip.decompress(dst.read_bytes()) != sample:
        raise RuntimeError('wrong output')
    counts['verified_files'] = 1
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='new private directory outside Git')
    try:
        print(json.dumps(smoke(parser.parse_args().directory)))
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        print(str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__, file=sys.stderr)
        sys.exit(1)
