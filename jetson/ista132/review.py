"""Review private synthetic functions locally before using the restricted grader."""
import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path

from quality.ista110.bundle import verified
from quality.repair62.evaluate import check
from quality.response_format import function


def review(path, digest, grade=False):
    text = path.read_text()
    case = verified('confirm')[0][0]
    if case.id != 'page_chunks' or sha256(text.encode()).hexdigest() != digest:
        raise ValueError('Check the repair receipt')
    if grade:
        return check(case, dict(answer=text, finish='stop'), islower_check=True)
    label, src = function(text, case.name, case.args)
    if not src:
        raise ValueError(label)
    return ast.unparse(ast.parse(src))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('digest')
    parser.add_argument('--grade-reviewed', action='store_true')
    args = parser.parse_args()
    value = review(args.path, args.digest, args.grade_reviewed)
    print(json.dumps(value, sort_keys=True) if args.grade_reviewed else value)
