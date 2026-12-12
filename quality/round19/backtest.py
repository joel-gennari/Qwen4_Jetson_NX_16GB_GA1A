"""Apply the frozen two-module protocol to seeded reductions of public repository flows."""
import argparse
import json
from pathlib import Path

from quality.round19 import prepare as p, evaluate, report, files, layout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bank', choices=['history','hard'])
    parser.add_argument('stage', choices=['first','next','report'])
    parser.add_argument('--prepare', type=Path)
    parser.add_argument('--reviewed', type=Path)
    parser.add_argument('--originals', type=Path)
    args = parser.parse_args()
    if args.bank == 'history':
        from quality.round19.history import TASKS
    else:
        from quality.round19.hard import TASKS
    label = 'projects_' + args.bank
    original_bank = p.bank
    p.bank = lambda requested: TASKS if requested == label else original_bank(requested)
    if args.stage == 'report':
        folder = p.ROOT/label
        result = report.report(label)
        for name, data in [('summary',result), ('files',files.check(label,args.originals,args.reviewed)),
                           ('layout',layout.check(label,args.originals,args.reviewed))]:
            (folder/(name+'.json')).write_text(json.dumps(data,indent=2)+'\n')
        print(result['gains'], result['targeted']['solves'])
    elif args.prepare:
        evaluate.save(args.prepare, p.jobs(label, args.stage))
    else:
        evaluate.evaluate(label, args.stage, args.reviewed, args.originals)


if __name__ == '__main__':
    main()
