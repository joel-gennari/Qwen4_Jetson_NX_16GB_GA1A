"""Export one prompt per file for blind comparison, with no answers or test data."""
from argparse import ArgumentParser
from pathlib import Path

from .prepare import problems
from .challenge import TASKS as CHALLENGE
from quality.decomp45.prepare import inputs


def export(folder):
    folder.mkdir(mode=0o700)
    extra = [dict(id=k,problem=v) for k,v in inputs(CHALLENGE).items()]
    for job in problems()+extra:
        with (folder/(job['id']+'.txt')).open('x',encoding='utf-8') as stream:
            stream.write(job['problem'])


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path,help='New directory outside the checkout')
    export(parser.parse_args().folder)
