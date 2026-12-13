"""Serve the private router while the owning client holds stdin open."""
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import time
import urllib.request

RUNTIME = Path(__file__).resolve().parent.name
LIBS = ('dot-experiment/group15/full/libggml-cuda.so.1', 'tune/compact/libllama-common.so.1',
        f'{RUNTIME}/libllama-server-impl.so', 'coding-build/shortlist/libllama.so.1')
CMD = ['./serve','IQ1_M','0','32768','18094','--temp','0','-b','1024','-ub','1024',
       '--chat-template-file','contracts16/contract.jinja','--spec-ngram-simple-size-n','8',
       '--spec-ngram-simple-size-m','48','-md','models/dflash-Qwen4-35B-A3B-Q8_0.gguf',
       '--spec-type','ngram-simple,draft-dflash2','--spec-draft-n-max','4']


def stop(*_):
    raise SystemExit(130)


def connected():
    # No commands or prompts travel on the control channel.
    return not select.select([sys.stdin],[],[],1)[0]


def main():
    http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    paths = ':'.join(str(Path(f).resolve().parent) for f in LIBS[:-1])
    env = dict(os.environ, LD_LIBRARY_PATH=paths, GGML_CUDA_GRAPH_CHUNK_SIZE='512',
               QWEN4_MIXED='1', QWEN4_BUILD='shortlist')
    signal.signal(signal.SIGTERM,stop)
    proc = subprocess.Popen(CMD,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic()+150
        while proc.poll() is None and time.monotonic()<deadline:
            if not connected():
                return
            try:
                with http.open('http://127.0.0.1:18094/health',timeout=1) as response:
                    if json.load(response)['status']=='ok':
                        break
            except OSError:
                pass
        else:
            raise RuntimeError('Resident startup failed')
        maps = Path(f'/proc/{proc.pid}/maps').read_text()
        if any(str(Path(f).resolve()) not in maps for f in LIBS):
            raise RuntimeError('Unexpected resident libraries')
        with http.open('http://127.0.0.1:18094/props',timeout=5) as response:
            props=json.load(response)
            if RUNTIME=='resident29' and (props.get('qwen4_prompt_batch_max')!=1024 or
                                           props.get('qwen4_prompt_batch_auto_max')!=512):
                raise RuntimeError('Missing adaptive prompt batching')
            if props.get('qwen4_depth_max')!=4:
                raise RuntimeError('Missing per-request controls')
        print(RUNTIME,flush=True)
        while connected():
            if proc.poll() is not None:
                raise RuntimeError('Server exited')
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__=='__main__':
    main()
