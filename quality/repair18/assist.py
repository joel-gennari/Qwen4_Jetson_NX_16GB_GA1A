"""Print one Python repair request. Never execute code or contact an endpoint."""
import argparse
import json
import keyword
import sys

from quality.repair18.rewrite import prompt
from quality.repair18.line import body


def identifier(value):
    return isinstance(value, str) and value.isidentifier() and not keyword.iskeyword(value)


def build(job, retry=False):
    name, parameters, spec = job['name'], job['parameters'], job['spec']
    if not identifier(name) or not isinstance(parameters, list) or not all(map(identifier, parameters)):
        raise ValueError('Expected a function name and a list of parameter names')
    if len(set(parameters)) != len(parameters) or not isinstance(spec, str) or not spec.strip():
        raise ValueError('Provide distinct parameter names and a specification')
    params = ', '.join(parameters)
    if retry:
        cases = job['examples']
        if not isinstance(cases, list) or len(cases) != 2:
            raise ValueError('Provide two examples as [[arguments, expected], ...]')
        for args, expected in cases:
            if not isinstance(args, list) or len(args) != len(parameters) or type(expected) not in (bool, str, int):
                raise ValueError('Check example arity and scalar expected values')
        text = prompt(name, params, spec, examples=cases)
    else:
        broken = job['broken']
        if not isinstance(broken, str) or not broken.strip() or len(broken.splitlines()) != 1:
            raise ValueError('Provide one broken expression without the return keyword')
        text = prompt(name, params, spec, broken)
    return body(text, "examples" if retry else "plain")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--retry', action='store_true', help='After a failed check, use two examples and omit the broken expression')
    parser.add_argument('--api', action='store_true', help='Print the streaming chat completions JSON body')
    args = parser.parse_args()
    try:
        request = build(json.load(sys.stdin), retry=args.retry)
    except (KeyError, ValueError, TypeError) as error:
        parser.error(f'Invalid job ({error})')
    print(json.dumps(request) if args.api else request['messages'][0]['content'])


if __name__ == '__main__':
    main()
