"""Render a joint request or focused retries after manual public test review."""
import argparse
import json
import sys

from quality.repair18.assist import identifier
from quality.round19 import assist, prepare, run


def requests(task, failed):
    modules = task['modules']
    if len(modules) != 2 or modules[0]['name'] == modules[1]['name']:
        raise ValueError('Expected two distinct modules')
    retries = [assist.request(fn) for fn in modules]
    if failed:
        chosen = {fn['name'] for fn in modules} if failed == ['@caller'] else set(failed)
        if not chosen <= {fn['name'] for fn in modules}:
            raise ValueError('Specify failed function names or @caller alone')
        return [r for fn,r in zip(modules, retries) if fn['name'] in chosen]
    caller = task['caller']
    if not all(map(identifier,caller['parameters'])):
        raise ValueError('Invalid caller parameters')
    functions = [(fn['name'], ', '.join(fn['parameters']), fn['spec'], fn['broken']) for fn in modules]
    prompt = prepare.joint(task['name'], task['issue'], functions,
                           (', '.join(caller['parameters']),caller['expression']))
    return [run.body(prompt, 'patch')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--failed', nargs='+', help='Failing function names, or @caller for integration only')
    parser.add_argument('--api', action='store_true', help='Print one streaming request body per line')
    args = parser.parse_args()
    try:
        jobs = requests(json.load(sys.stdin), args.failed)
    except (KeyError, TypeError, ValueError) as error:
        parser.error(f'Invalid job ({error})')
    for job in jobs:
        print(json.dumps(job) if args.api else job['messages'][0]['content']+'\n')


if __name__ == '__main__':
    main()
