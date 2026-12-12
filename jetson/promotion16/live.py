"""Guarded live smoke check. Run from the runtime root against a qualified round 16 comparison."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import urllib.request


def references(out):
    if (out/'mode').read_text().strip() != 'compare' or (out/'exit').read_text().strip() != '0':
        raise ValueError('Require a completed comparison')
    digest = sha256(Path('contracts16/contract.jinja').read_bytes()).hexdigest()
    if (out/'template.sha256').read_text().split()[0] != digest:
        raise ValueError('Unexpected template')
    rows = [json.loads(line) for i in range(6) for line in (out/f'{i}.jsonl').read_text().splitlines()]
    rows = [row for row in rows if row['arm'] == 'B']
    hashes = {row['case']: row['sha256'] for row in rows}
    holdout = {'json_abs_order', 'json_divmod', 'json_zip', 'json_lengths'}
    if len(rows) != 29 or len(hashes) != 29 or not holdout <= hashes.keys() or any(
            row['depth'] != 4 or row['gpu'] != 'group15/full' for row in rows):
        raise ValueError('Require the confirmed candidate including all four held-out tasks')
    return hashes


def running():
    pid = Path('logs/server.pid').read_text().strip()
    proc = Path('/proc') / pid
    paths = {line.split()[-1] for line in (proc/'maps').read_text().splitlines()}
    root = Path.cwd()
    for line in Path('boost.sha256').read_text().splitlines():
        lib = line.split()[1]
        if '.so' in lib and str((root/lib).resolve(strict=True)) not in paths:
            raise ValueError('Missing library ' + lib)
    argv = (proc/'cmdline').read_text().split('\0')
    # serve sets batch defaults first. Only the last override of each flag counts.
    options = dict(zip(argv, argv[1:]))
    for flag, value in (('--port', '8094'), ('--host', '127.0.0.1'),
                        ('-c', '32768'), ('-b', '1024'), ('-ub', '1024'),
                        ('--spec-draft-n-max', '4'), ('-md', 'models/dflash-Qwen4-35B-A3B-Q8_0.gguf'),
                        ('--chat-template-file', str(root/'contracts16/contract.jinja'))):
        if options.get(flag) != value:
            raise ValueError('Unexpected ' + flag)
    with urllib.request.urlopen('http://127.0.0.1:8094/props', timeout=10) as response:
        if json.load(response)['default_generation_settings']['n_ctx'] != 32768:
            raise ValueError('Unexpected context')
    return pid


def smoke(out):
    from bench import generate
    from edits import match_code
    from trial16 import TASKS, extra, signature
    approved = references(out)
    pid = running()
    log = Path(Path('logs/latest').read_text().strip())
    calendar = list(extra('calendar'))
    rotation, = (case for case in TASKS if case[0] == 'json_rotate')
    for task, expected in [calendar[1], next(extra('quota')), calendar[2], (rotation, None)]:
        offset = log.stat().st_size
        row = generate(8094, task, 0)
        with log.open('rb') as stream:
            stream.seek(offset)
            routes = [s.split(b'qwen4_route=')[1].split()[0].decode() for s in stream
                      if b'qwen4_route=' in s]
        answer = row.pop('answer')
        name = row['case']
        route = 'edits' if expected else 'coding'
        if expected:
            valid = match_code(answer, expected)
        elif name == 'quota':
            valid = signature(name, answer)
        else:
            values = json.loads(answer)
            valid = values == task[3] and all(type(v) is int for v in values)
        digest = sha256(answer.encode()).hexdigest()
        if (not valid or digest != approved[name] or row['finish'] != 'stop' or
                row['timings']['cache_n'] or routes != [route] or running() != pid):
            raise ValueError('Live verification failed on ' + name)
        print(json.dumps(dict(case=name, route=route, sha256=digest, tokens=row['timings']['predicted_n'],
                              wall_s=row['total_s'], verified=True)), flush=True)


if __name__ == '__main__':
    # Pass the deployed directory containing trial16.py and its peers, then the comparison output.
    sys.path[:0] = [str(Path(sys.argv[1]).resolve()), str(Path.cwd())]
    smoke(Path(sys.argv[2]))
