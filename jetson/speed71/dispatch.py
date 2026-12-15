"""Summarise only the controlled dispatch markers. Never export server logs."""
from pathlib import Path
import json
import re
import sys


def paths(root):
    expected = {'xs':4, 'xxs':5, 's':4}
    rows = []
    for i,arm in enumerate('ABBAAB'):
        seen = {}
        with (root/f'{i}.server.log').open('rb') as stream:
            for line in stream:
                for m in re.finditer(rb'GA1A_DOWN72 ([a-z]+) mode=([0-9]+)',line):
                    name, mode = m[1].decode(), int(m[2])
                    if expected.get(name)!=mode:
                        raise ValueError('Unexpected branch')
                    seen[name]=mode
        if seen != (expected if arm=='B' else {}):
            raise ValueError(f'Check dispatch for run {i}')
        rows.append(dict(index=i,arm=arm,dispatch=seen))
    return rows


if __name__ == '__main__':
    print(json.dumps(paths(Path(sys.argv[1])), indent=2))
