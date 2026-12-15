"""Discard replies after taking hashes for offline checks."""
import ast
import json
from pathlib import Path
import re
import sys


def fingerprint(answer, kind):
    from client import digest
    try:
        if kind == 'short':
            return digest(json.dumps(json.loads(answer)))
        fence = re.search(r'```(?:python|py)?\s*\n(.*?)```', answer, re.S)
        return digest(ast.dump(ast.parse((fence[1] if fence else answer).strip())))
    except (SyntaxError, ValueError, RecursionError):
        return None


def run(directory, engine, block, log):
    from client import generate, payload, request
    with request('slots') as stream:
        slot, = json.load(stream)
    if slot['is_processing'] or slot['n_ctx'] != 32768:
        raise RuntimeError('Wrong slot')
    for name, text, limit, kind in json.loads((directory/'jobs.json').read_text())[block]:
        body = payload(text)
        if kind != 'short':
            del body['reasoning_budget_tokens'], body['chat_template_kwargs']
            body['max_tokens'] = limit
        answer, row = generate(body, log)
        if row['thought'] != (kind == 'short'):
            raise RuntimeError('Unexpected reasoning signal')
        expected = ['edits' if kind == 'edit' else 'coding']
        if engine == 'stock':
            if row['draft_n'] or row['routes']:
                raise RuntimeError('Stock used optimizations')
        elif row['routes'] != expected:
            raise RuntimeError('Unexpected route')
        print(json.dumps(dict(row, name=name, kind=kind, engine=engine, block=block,
                              parsed_hash=fingerprint(answer, kind))), flush=True)


if __name__ == '__main__':
    run(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4]))
