"""Opt-in single-task experiment. No grading, tools, conversation history or writes."""
import argparse
from http.client import HTTPException
import sys

from chat.review_transport import Stopped
from quality.decomp45.solve import generate, SIGNATURE
from quality.public32.prepare import RULES
from .route import GUIDANCE, choice, prompt, solve
from .strategies import custom


def run(task, mode, request, log):
    if not SIGNATURE.search(task) or len(task)>131072:
        raise ValueError('Expected one bounded Python function request')
    problem = RULES + task

    def send(text, limit, budget):
        return request(text, limit, budget), 'stop'

    if mode == 'custom':
        log('CUSTOM')
        answer, _ = custom(problem, send)
    else:
        reply, finish = send(prompt(problem, mode), 3072, 256)
        name, valid = choice(reply, finish)
        log(name if valid else 'Invalid choice. Falling back to PLAN.')
        answer, _ = solve(problem, name, send)
    return answer


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=(*GUIDANCE,'custom'))
    args = parser.parse_args()
    try:
        answer = run(sys.stdin.read(131073),args.mode,generate,
                     lambda text:print(text,file=sys.stderr,flush=True))
    except (Stopped, HTTPException, OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError):
        parser.exit(1,'Check the Python task, idle slot, context and response limits.\n')
    print(answer)
