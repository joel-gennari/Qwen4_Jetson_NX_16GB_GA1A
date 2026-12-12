"""Use a fresh private root. Review synthetic functions before both grading stages."""
import argparse
import json
from pathlib import Path

from quality.round19.feedback_trial import original_jobs
from quality.search23.cases import TASKS

JOBS = original_jobs(TASKS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('first','next','finish','report'))
    parser.add_argument('--reviewed', type=Path)
    parser.add_argument('--out', type=Path, default=Path('results/2026-12-13/lab-23/search'))
    args = parser.parse_args()
    if args.stage == 'first':
        for job in JOBS:
            print(json.dumps(job))
        return
    from quality.search23.evaluate import prepare, finish, summary
    if args.stage != 'report' and not args.reviewed:
        parser.error('Inspect the synthetic answers and supply --reviewed PRIVATE_ROOT')
    if args.stage == 'next':
        args.out.mkdir(exist_ok=True, parents=True)
        for job in prepare(args.reviewed,args.out):
            print(json.dumps(job))
        return
    if args.stage == 'finish':
        finish(args.reviewed,args.out)
    print(json.dumps(summary(args.out),indent=2))


if __name__ == '__main__':
    main()
