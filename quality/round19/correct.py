"""Print one correction request from a reviewed Python function and two public outcomes."""
import argparse
import json
import sys
from quality.round19 import assist, feedback_trial, run, thinking


def request(job, short):
    assist.request(job)
    outcomes = job['outcomes']
    if not isinstance(outcomes,list) or len(outcomes)!=2 or not all(isinstance(x,str) and x for x in outcomes):
        raise ValueError('Give two visible outcomes in example order')
    if outcomes == ['pass','pass']:
        raise ValueError('Both examples pass. Review independent checks before retrying.')
    implementation = job['implementation']
    if not isinstance(implementation,str) or not implementation.strip():
        raise ValueError('Provide the previous implementation')
    text = feedback_trial.prompt(job['name'], ', '.join(job['parameters']), job['spec'],
                                 implementation, job['examples'], outcomes)
    return thinking.short(text) if short else run.body(text,'rewrite')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api', action='store_true', help='Print streaming chat completions body')
    parser.add_argument('--short', action='store_true', help='Set Short reasoning in the API body')
    args = parser.parse_args()
    if args.short and not args.api:
        parser.error('Use --api for Short settings or select Short in your client')
    try:
        data = request(json.load(sys.stdin),args.short)
    except (KeyError, ValueError, TypeError) as exc:
        parser.error(f'Invalid job ({exc})')
    print(json.dumps(data) if args.api else data['messages'][0]['content'])


if __name__ == '__main__':
    main()
