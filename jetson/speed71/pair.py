"""Run one guarded arm. Discard generated source after hashing and parsing."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


def parsed(name, text):
    block = re.fullmatch(r'\s*```(?:py|python)?\s*\n(.*?)```\s*',text,re.S)
    try:
        tree = ast.parse((block[1] if block else text).strip())
    except (ValueError, SyntaxError, RecursionError):
        return False
    return sum(isinstance(x,ast.FunctionDef) and x.name == name for x in tree.body)==1


def measure(log, jobs):
    from bench import generate
    for job in jobs:
        pos = log.stat().st_size
        row = generate(18094, job['task'], 0)
        answer = row.pop('answer')
        with log.open('rb') as f:
            f.seek(pos)
            routes = [l.split(b'qwen4_route=')[1].split()[0].decode() for l in f if b'qwen4_route=' in l]
        if len(routes) != 1 or row['timings']['cache_n']:
            raise ValueError('Unexpected route count or cache reuse')
        row.update(sha256=sha256(answer.encode()).hexdigest(),route=routes[0])
        if 'parsed' in job['expected']:
            row['parsed'] = parsed(row['case'],answer)
        row['different'] = [key for key,val in job['expected'].items()
                            if row.get(key,row['timings'].get(key)) != val]
        print(json.dumps(row), flush=True)


if __name__ == '__main__':
    import compare
    directory, i, gpu = sys.argv[1:]
    groups = json.loads(Path(__file__).with_name('tasks.json').read_text())
    order = [(arm,tasks) for tasks,arms in zip(groups,('AB','BA','AB')) for arm in arms]
    compare.trial(Path(directory).resolve(),int(i),schedule=order,
                  libraries=dict(A='group15/full',B=gpu),
                  measure=measure,depth=4,template=compare.ROOT/'contracts16/contract.jinja')
