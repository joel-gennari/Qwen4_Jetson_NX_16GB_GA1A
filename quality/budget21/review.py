"""Print one repair request from reviewed public results. No execution or network I/O."""
import argparse
import json
import sys

from quality.budget21.run import payload, BUDGETS
from quality.round19 import correct


def decide(job, budget):
    results = job['outcomes']
    if not isinstance(results,list) or len(results)!=2 or any(r not in ('pass','wrong','error') for r in results):
        raise ValueError('Provide exactly two public results using pass, wrong or error')
    attempt = job['corrections']
    if type(attempt) is not int or attempt not in (0,1):
        raise ValueError('Set corrections to 0 for the first review or 1 after correction')
    if results == ['pass','pass']:
        return dict(action='verify', message='Check the caller and independent cases before accepting.')
    if attempt:
        return dict(action='stop', message='Correction already tried. Investigate the failing check manually.')
    text = correct.request(job,False)['messages'][0]['content']
    return dict(action='review', request=payload(text,budget))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--budget',type=int,required=True,choices=BUDGETS)
    args = parser.parse_args()
    try:
        print(json.dumps(decide(json.load(sys.stdin),args.budget),indent=2))
    except (ValueError,KeyError,TypeError) as exc:
        parser.error(str(exc))
