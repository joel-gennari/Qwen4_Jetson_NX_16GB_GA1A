"""Consume a single trusted chat-helper payload. Never log user content or reasoning."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request

BASE = 'http://127.0.0.1:18094/'
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def stop(*_):
    raise SystemExit(130)


def run():
    # Only the helper selects model, endpoint and generation settings.
    request = sys.stdin.buffer.readline(131073)
    if not request.endswith(b'\n') or len(request)>131072:
        raise ValueError('Expected one bounded request')
    payload = json.loads(request)
    if payload.get('model')!='qwen4' or payload.get('stream') is not True:
        raise ValueError('Expected streaming chat completion')
    signal.signal(signal.SIGTERM,stop)
    command = ['./serve','IQ1_M','0','4096','18094','--temp','0','--no-warmup',
               '--chat-template-file','contracts16/contract.jinja']
    proc = subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            if proc.poll() is not None:
                raise RuntimeError('Trial startup failed')
            try:
                with HTTP.open(BASE+'health',timeout=1) as response:
                    if json.load(response)['status']=='ok':
                        break
            except OSError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError('Trial startup timed out')
        maps = Path(f'/proc/{proc.pid}/maps').read_text()
        for file in ('lab23/libllama.so.1','dot-experiment/group15/full/libggml-cuda.so.1',
                     'tune/compact/libllama-common.so.1','router/r6/libllama-server-impl.so'):
            if str(Path(file).resolve()) not in maps:
                raise RuntimeError('Unexpected trial library')
        print('Lab ready',os.environ['PROBE_START'],os.environ['QWEN4_TOPK'],file=sys.stderr,flush=True)
        req = urllib.request.Request(BASE+'v1/chat/completions',request,{'Content-Type':'application/json'})
        with HTTP.open(req,timeout=390) as stream:
            for line in stream:
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=7)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__=='__main__':
    try:
        run()
    except Exception as exc:
        # Do not expose requests or HTTP error bodies.
        print('Trial failure',type(exc).__name__,file=sys.stderr)
        sys.exit(1)
