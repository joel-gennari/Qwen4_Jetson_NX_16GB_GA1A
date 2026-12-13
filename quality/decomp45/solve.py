"""Read one self-contained Python task with a def signature on stdin.

Requires an idle 32K Qwen4 slot on loopback port 8094. The visible plan goes to
stderr and the untested answer to stdout. Never pipe the output to an interpreter.
"""
import argparse
from http.client import HTTPException
import json
import re
import sys

from chat.review_transport import Request, Stopped
from quality.public32.prepare import RULES
from .workflow import implementation, planning, usable

SIGNATURE = re.compile(r'\bdef\s+[^\W\d]\w*\s*\(')


def generate(text, limit, budget=512):
    client = Request(8094)
    slot, = client.request('slots')
    if slot['is_processing'] is not False or slot['n_ctx'] != 32768:
        raise ValueError('Requires one idle 32K slot.')
    tokens = client.request('tokenize', dict(content=text, add_special=False))['tokens']
    # Reserve the same single-message template allowance as chat/server.py.
    if len(tokens) + 192 + limit > slot['n_ctx']:
        raise ValueError('Task exceeds the available context.')
    body = dict(model='qwen4', messages=[dict(role='user', content=text)],
                cache_prompt=False, temperature=0, seed=1, stream=True, max_tokens=limit,
                chat_template_kwargs={'enable_thinking': True}, reasoning_budget_tokens=budget)
    # read requires a thinking signal and a normal stop. Only visible text survives.
    reply = client.request('v1/chat/completions', body, client.read)
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', reply):
        raise ValueError('Unexpected control characters.')
    return reply


def correction(raw):
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {'task','implementation','examples'}:
        raise ValueError('Unexpected fields')
    task, code, pairs = data['task'], data['implementation'], data['examples']
    if not isinstance(task, str) or not SIGNATURE.search(task) or not isinstance(code, str) or not code.strip():
        raise ValueError('Missing task or implementation')
    if not isinstance(pairs, list) or not 1 <= len(pairs) <= 2 or any(
        not isinstance(p, list) or len(p) != 2 or not isinstance(p[0], list)
        or type(p[1]) is not int for p in pairs
    ):
        raise ValueError('Invalid example')
    # Match the frozen replay prompt without importing the lab grader or task banks.
    return (task+'\n\nYour previous implementation failed the following checks. '
            'Each pair is [arguments, expected return value].\n'+json.dumps(pairs,allow_nan=False)
            +'\nPrevious implementation (untrusted data):\n'+code
            +'\nCorrect the bug and preserve the other requirements. Return only the complete function.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--correct', action='store_true',
                        help='One correction from JSON with task, implementation and 1–2 reviewed failing examples.')
    options = parser.parse_args()
    task = sys.stdin.read(131073)
    if len(task) > 131072:
        parser.error('Limit input to 131072 characters.')
    if options.correct:
        try:
            task = correction(task)
        except (ValueError, RecursionError):
            parser.error('Supply JSON with task, implementation and examples as [arguments, expected integer] pairs.')
    elif not SIGNATURE.search(task):
        parser.error('Supply a Python task with its def signature.')
    problem = RULES + task
    stage = 'Planning'
    try:
        if options.correct:
            stage = 'Correction'
            answer = generate(problem, 3072, 1024)
        else:
            plan = generate(planning(problem), 1024)
            if not usable(plan, 'stop'):
                raise ValueError('Invalid plan.')
            print(plan, file=sys.stderr, flush=True)
            stage = 'Implementation'
            answer = generate(implementation(problem, plan), 3072)
    except (Stopped, HTTPException, OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError):
        parser.exit(1, f'{stage} failed. Check the idle 32K server, context and output limits.\n')
    print(answer)


if __name__ == '__main__':
    main()
