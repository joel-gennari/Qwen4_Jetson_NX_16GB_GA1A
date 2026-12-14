"""One question on stdin. No evaluation of generated code or automatic retries."""
import argparse
from http.client import HTTPException
import json
import sys

from chat.review_transport import Request, Stopped
from chat.specialists import select
from chat.boost_request import boost_full
from quality.calculation51 import calculator


def domain(question):
    profile = select(question, trial=True) or {}
    key = profile.get('variant', profile.get('key'))
    return key if key in ('math', 'optimization', 'exact-text') else None


def solve(question, generate, *, explicit=False):
    key = domain(question)
    if not key and explicit and not question.lstrip().startswith('/'):
        key = 'manual'
    if not key:
        raise ValueError('This request does not select a supported calculation domain.')
    text = calculator.prompt(question)
    reply = generate(text)
    result = calculator.run(question, reply)
    if result is None:
        raise ValueError('No valid calculation was returned.')
    return key, json.loads(reply), result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    question = sys.stdin.read(16385)
    if not question.strip() or len(question) > 16384:
        parser.error('Supply a question of up to 16,384 characters.')
    try:
        key, operation, result = solve(question, lambda text: boost_full(Request(8094), text))
    except (Stopped, HTTPException, OSError, RuntimeError, ValueError, KeyError, TypeError):
        parser.exit(1, 'No calculation. Check the selected task, model availability and input limits.\n')
    print('Check the selected operation and arguments:', key, json.dumps(operation), file=sys.stderr)
    print(result)


if __name__ == '__main__':
    main()
