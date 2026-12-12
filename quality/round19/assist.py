"""Render a fresh request for one failed function. No network or code execution."""
import argparse
import json
import sys

from quality.repair18.assist import build
from quality.round19.prepare import fresh
from quality.round19.run import body


def request(job):
    # Reuse the previous prompt helper's name, parameter and example checks.
    build(job, retry=True)
    prompt = fresh(job['name'], ', '.join(job['parameters']), job['spec'], job['examples'])
    return body(prompt, 'rewrite')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api', action='store_true', help='Print the chat completions request body')
    args = parser.parse_args()
    try:
        payload = request(json.load(sys.stdin))
    except (KeyError, ValueError, TypeError) as exc:
        parser.error(f'Invalid job ({exc})')
    print(json.dumps(payload) if args.api else payload['messages'][0]['content'])


if __name__ == '__main__':
    main()
