"""Child of tune/monitor.py. Keep the isolated server and client in its process group."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import manager
from manager import BUNDLE, HTTP, loaded, require, slots


def launch():
    paths = ['dot-experiment/group15/full', 'tune/compact', 'router/r6']
    env = dict(os.environ, LD_LIBRARY_PATH=':'.join(os.path.abspath(p) for p in paths),
               QWEN4_MIXED='1', QWEN4_BUILD='shortlist', GGML_CUDA_GRAPH_CHUNK_SIZE='512')
    args = ['./serve', 'IQ1_M', '0', '32768', '18094', '--sleep-idle-seconds', '600',
            '--temp', '0', '-b', '1024', '-ub', '1024', '--chat-template-file',
            os.path.abspath('contracts16/contract.jinja'), '--spec-ngram-simple-size-n', '8',
            '--spec-ngram-simple-size-m', '48', '-md', 'models/dflash-Qwen4-35B-A3B-Q8_0.gguf',
            '--spec-type', 'ngram-simple,draft-dflash2', '--spec-draft-n-max', '4']
    return args, env


def stop(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def ready(proc):
    deadline = time.monotonic()+240
    while time.monotonic() < deadline:
        require(not manager.cancelled and proc.poll() is None, 'Server exited or cancelled')
        try:
            with HTTP.open('http://127.0.0.1:18094/health', timeout=1) as response:
                if json.load(response)['status'] == 'ok':
                    break
        except OSError:
            pass
        time.sleep(1)
    else:
        raise TimeoutError('Server startup timed out')
    require(manager.processes() == [proc.pid], 'Another inference process')
    slots(18094)
    (BUNDLE/'loaded').write_text(''.join(name+'\n' for name in loaded(proc.pid)))


def trial(server, options):
    deadline = time.monotonic()+3600
    with (BUNDLE/'report.json').open('x') as report, (BUNDLE/'client.log').open('x') as log:
        args = [sys.executable, '-B', BUNDLE/'client.py', BUNDLE, *options]
        client = subprocess.Popen(args, stdout=report, stderr=log, stdin=subprocess.DEVNULL)
        try:
            while client.poll() is None:
                require(not manager.cancelled and server.poll() is None, 'Server exited or cancelled')
                require(time.monotonic() < deadline, 'Client deadline exceeded')
                time.sleep(0.2)
            require(client.returncode == 0, 'Snapshot client failed')
        finally:
            stop(client)
    require(server.poll() is None and not manager.cancelled, 'Unexpected server exit')
    result = json.loads((BUNDLE/'report.json').read_text())
    require(result.get('ok') is True and result.get('smoke_passed') is True, 'Incomplete client report')
    slots(18094)
    loaded(server.pid)


def main():
    parent = Path(f'/proc/{os.getppid()}/cmdline').read_bytes().split(b'\0')
    require(parent[1:4] == [b'-B', b'tune/monitor.py', os.fsencode(BUNDLE/'guard.csv')],
            'This worker requires the monitored launcher')
    signal.signal(signal.SIGTERM, manager.cancel)
    signal.signal(signal.SIGINT, manager.cancel)
    args, env = launch()
    with (BUNDLE/'help.log').open('x') as log:
        subprocess.run(args + ['--help'], env=env, stdout=log, stderr=subprocess.STDOUT,
                       stdin=subprocess.DEVNULL, timeout=30, check=True)
    require('--slot-save-path' in (BUNDLE/'help.log').read_text(), 'Missing slot-save-path support')
    require(not manager.cancelled, 'Cancelled before launch')
    args.extend(['--slot-save-path', str(BUNDLE/'slots')+'/'])
    (BUNDLE/'command.json').write_text(json.dumps(args))
    with (BUNDLE/'server.log').open('x') as log:
        server = subprocess.Popen(args, env=env, stdout=log, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL)
        try:
            (BUNDLE/'server.pid').write_text(f'{server.pid}\n')
            ready(server)
            trial(server, sys.argv[1:])
        finally:
            stop(server)


if __name__ == '__main__':
    main()
