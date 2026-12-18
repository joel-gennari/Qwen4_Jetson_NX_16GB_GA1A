"""Offline inspection first, then restricted checks for an entire frozen arm."""
import argparse
from pathlib import Path

from jetson.ista133 import grade
from jetson.ista134.bundle import traded, tasks
from quality import ista134


def bank_for(group):
    if group == 'fresh':
        return ista134.tasks(), ista134.cases()
    if group == 'traded':
        return traded(), grade.cases()
    if group == 'rest':
        used = {j['name'] for j in traded()}
        return [j for j in tasks() if j['name'] not in used], grade.cases()
    if group == 'full':
        return tasks(), grade.cases()
    raise ValueError('Unknown bank')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('group', choices=('full','traded','rest','fresh'), nargs='?', default='full')
    parser.add_argument('--grade-reviewed', action='store_true')
    args = parser.parse_args()
    jobs, bank = bank_for(args.group)
    grade.review(args.root, args.grade_reviewed, jobs=jobs, bank=bank)
