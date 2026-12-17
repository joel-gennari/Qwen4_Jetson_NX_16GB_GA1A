"""One monitored server on the isolated port. Run only via the guarded launcher."""
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WEIGHTS = ROOT/'ista96'
BIN = ROOT/'llama.cpp/build/bin'
GPU = ROOT/'dot-experiment/down72/full'
SMOKE = ['digit', 'What is 3 plus 4? Reply with the digit only.', 24, '7']


def launch(mode, context, batch, depth, draft):
    stock = mode == 'stock'
    if mode == 'control':
        model = ROOT/'models/Qwen4-35B-A3B-UD-IQ1_M-00001-of-00002.gguf'
        ple = ROOT/'models/ple-IQ4_NL.gguf'
    else:
        model, ple = [WEIGHTS/line.split()[1] for line in (HERE/'weights.sha256').read_text().splitlines()]
    cmd = [str(BIN/'llama-server'), '-m', str(model), '--ple', str(ple), '-lm', 'mmap', '-lzm', 'on',
           '-ngl', '999', '-fit', 'off', '-fa', 'on', '-c', str(context), '-np', '1',
           '-b', str(batch), '-ub', str(batch), '--jinja', '--reasoning', 'off', '--cache-ram', '0',
           '--alias', 'qwen4', '--host', '127.0.0.1', '--port', '18094', '--temp', '0',
           '--min-p', '0.01', '--presence-penalty', '1.5']
    cuda = BIN if mode in ('stock', 'plain') else GPU
    libs = [cuda/'libggml-cuda.so.1']
    models = [model, ple]
    if stock:
        libs.extend(BIN/x for x in ('libllama-common.so.1', 'libllama.so.1', 'libllama-server-impl.so'))
    else:
        libs.extend([ROOT/'coding-build/shortlist/libllama.so.1', ROOT/'tune/compact/libllama-common.so.1',
                     ROOT/'router/r6/libllama-server-impl.so'])
        models.append(ROOT/f'models/dflash-Qwen4-35B-A3B-{draft}.gguf')
        cmd.extend(['--chat-template-file', str(ROOT/'contracts16/contract.jinja'),
                    '--spec-ngram-simple-size-n', '8', '--spec-ngram-simple-size-m', '48',
                    '-md', str(models[-1]),
                    '--spec-type', 'ngram-simple,draft-dflash2', '--spec-draft-n-max', str(depth)])
    # Do not put the stock bin directory ahead of any selected overrides.
    paths = [str(p.parent) for p in libs if p.parent != BIN] + ['/usr/local/cuda/lib64', str(BIN)]
    env = dict(os.environ, GGML_CUDA_GRAPH_CHUNK_SIZE='512', LD_LIBRARY_PATH=':'.join(paths))
    return cmd, env, [p.resolve() for p in libs] + models


def get(path):
    with urlopen('http://127.0.0.1:18094/'+path, timeout=2) as response:
        return json.load(response)


def ready(proc, paths, context):
    for _ in range(180):
        if proc.poll() is not None:
            raise RuntimeError('Server exited')
        try:
            if get('health')['status'] == 'ok':
                break
        except OSError:
            pass
        time.sleep(1)
    else:
        raise TimeoutError('Startup')
    maps = Path(f'/proc/{proc.pid}/maps').read_text()
    for path in paths:
        if str(path)+'\n' not in maps:
            raise RuntimeError('Missing mapping: '+path.name)
    slot, = get('slots')
    if slot['n_ctx'] != context or slot['is_processing']:
        raise RuntimeError('Unexpected slot')


def syntax_digest(text):
    fence = re.fullmatch(r'\s*```(?:python|py)?\s*\n(.*?)```\s*', text, re.S)
    try:
        return sha256(ast.dump(ast.parse((fence[1] if fence else text).strip())).encode()).hexdigest()
    except (SyntaxError, ValueError, RecursionError):
        return None


def measure(log, task, kind, stock, index):
    from bench import generate
    offset = log.stat().st_size
    row = generate(18094, task, 0)
    answer = row.pop('answer')
    with log.open('rb') as stream:
        stream.seek(offset)
        routes = re.findall(rb'qwen4_route=(\w+)', stream.read())
    if row['timings']['cache_n'] or row['finish'] not in ('length', 'stop'):
        raise ValueError('Bad request accounting')
    if len(routes) != int(not stock):
        raise ValueError('Unexpected route count')
    if kind == 'smoke' and (answer.strip() != '7' or row['finish'] != 'stop'):
        raise ValueError('Failed smoke')
    row.update(kind=kind, index=index, sha256=sha256(answer.encode()).hexdigest(),
               prompt_sha256=sha256(task[1].encode()).hexdigest(),
               route=routes[0].decode() if routes else 'stock')
    if kind == 'repair':
        with log.with_suffix('.private').open('a') as file:
            print(json.dumps([task[0], answer]), file=file)
    elif kind in ('edit', 'long'):
        row['ast'] = syntax_digest(answer)
    print(json.dumps(row), flush=True)


def run(out, index, mode, draft, context, batch, depth, block):
    spec = json.loads((HERE/'tasks.json').read_text())
    tasks = spec['probes'] if block == -1 else spec['blocks'][block]
    kinds = ['probe']*3 if block == -1 else ['long', 'long', 'edit'] + ['repair']*4
    cmd, env, paths = launch(mode, context, batch, depth, draft)
    log = out/f'{index}.log'
    with log.open('xb') as stream:
        proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
    try:
        ready(proc, paths, context)
        measure(log, SMOKE, 'smoke', mode == 'stock', index)
        for kind, task in zip(kinds, tasks, strict=True):
            measure(log, task, kind, mode == 'stock', index)
        dispatch = sorted(set(re.findall(r'GA1A_DOWN72 (\w+ mode=\d+)', log.read_text())))
        record = dict(mode=mode, context=context, batch=batch, depth=depth, block=block,
                      draft=None if mode == 'stock' else draft,
                      dispatch=dispatch, loaded=[str(p.relative_to(ROOT)) for p in paths])
        (out/f'{index}.json').write_text(json.dumps(record, indent=2)+'\n')
    finally:
        proc.terminate()
        try:
            proc.wait(25)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4], *map(int, sys.argv[5:]))
