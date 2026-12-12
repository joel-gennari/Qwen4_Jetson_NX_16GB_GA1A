"""Run a single guarded T7, shared or combined comparison on an idle Jetson."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SCHEDULE = [
    ('A', ['stock']), ('B', ['stock']), ('C', ['stock', 'tiles']),
    ('A', ['tiles']), ('B', ['tiles', 'sphere']), ('C', ['sphere']), ('A', ['sphere'])
]
LIBS = {'A':'round7/t7', 'B':'round11/t11', 'C':'replay2/combined'}


def suite(keys):
    sys.path.insert(0, str(ROOT))
    from check_routes import TASKS, FRESH, CASES, edit_case
    from lab.sustained import jobs
    if 'stock' in keys:
        tasks = [(t,None) for t in TASKS+FRESH]
        tasks.insert(1,edit_case(*CASES[0]))
        tasks.insert(3,edit_case(*CASES[1]))
        yield from tasks
    for name in keys:
        prompt = jobs[name]+' Give a single Python code block with type hints, a docstring and six unittest cases including edge cases. Standard library only. No explanation.'
        yield (name,prompt,1536,None),None


def benchmark(log, keys):
    from bench import generate
    from edits import match_code
    refs = {r['case']:r for name in ('code','sustained')
            for r in map(json.loads,(ROOT/f'lab-07/t7/{name}.jsonl').read_text().splitlines())}
    for task, expected in suite(keys):
        before = log.stat().st_size
        row = generate(18094,task,0)
        with log.open('rb') as f:
            f.seek(before)
            routes = [line.split(b'qwen4_route=')[1].split()[0].decode() for line in f if b'qwen4_route=' in line]
        route = 'edits' if expected else 'coding'
        if routes != [route]:
            raise ValueError('Unexpected route')
        ref = refs[row['case']]
        answer = row.pop('answer')
        row['sha256'] = hashlib.sha256(answer.encode()).hexdigest()
        row['route'] = route
        if expected:
            row['reference_ast'] = match_code(answer,expected)
        print(json.dumps(row),flush=True)
        if (answer != ref['answer'] or row['finish'] != ref['finish'] or
                row['timings']['predicted_n'] != ref['timings']['predicted_n'] or
                row['timings']['cache_n'] or not row.get('reference_ast', True)):
            raise ValueError('Parity failure on '+row['case'])


def trial(output, index, *, schedule=SCHEDULE, libraries=LIBS, measure=benchmark,
          depth=3, min_prob=None, common=None, template=None):
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    arm, keys = schedule[index]
    gpu = ROOT/'dot-experiment'/libraries[arm]
    if libraries[arm] != LIBS['A']:
        subprocess.run(['sha256sum','--quiet','-c','qualification.txt'],cwd=gpu,check=True)
    paths = [gpu/'candidate.so', (common or ROOT/'tune/compact')/'libllama-common.so.1',
             ROOT/'router/r6/libllama-server-impl.so', ROOT/'coding-build/shortlist/libllama.so.1']
    env = dict(os.environ, QWEN4_MIXED='1', QWEN4_BUILD='shortlist', GGML_CUDA_GRAPH_CHUNK_SIZE='512',
               LD_LIBRARY_PATH=':'.join(str(x.parent) for x in paths[:3]))
    cmd = ['./serve','IQ1_M','0','32768','18094','-b','1024','-ub','1024','--temp','0',
           '--spec-ngram-simple-size-n','8','--spec-ngram-simple-size-m','48',
           '-md','models/dflash-Qwen4-35B-A3B-Q8_0.gguf','--spec-type','ngram-simple,draft-dflash2',
           '--spec-draft-n-max',str(depth)]
    if template is not None:
        cmd.extend(['--chat-template-file', str(template)])
    if min_prob is not None:
        cmd.extend(['--spec-draft-p-min', str(min_prob)])
    log = output/f'{index}.server.log'
    with log.open('xb') as f:
        p = subprocess.Popen(cmd,env=env,stdout=f,stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            if p.poll() is not None:
                raise RuntimeError('Server exited')
            try:
                with urllib.request.urlopen('http://127.0.0.1:18094/health',timeout=1) as r:
                    if json.load(r)['status']=='ok':
                        break
            except OSError:
                pass
            time.sleep(1)
        else:
            raise TimeoutError('Server did not start')
        maps = Path(f'/proc/{p.pid}/maps').read_text()
        if not all(str(x)+'\n' in maps for x in paths) or 'n_ctx_slot = 32768' not in log.read_text():
            raise ValueError('Unexpected backend or context')
        digest = subprocess.check_output(['sha256sum','candidate.so'],cwd=gpu,text=True).split()[0]
        print(f'{index} {arm} verified {digest}',file=sys.stderr,flush=True)
        measure(log,keys)
    finally:
        p.terminate()
        try:
            p.wait(30)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            raise


if __name__ == '__main__':
    trial(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
