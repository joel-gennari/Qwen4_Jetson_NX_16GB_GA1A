"""Prepare local private review files. Export only verified aggregate measurements."""
import json
from pathlib import Path
import sys

from jetson.ista147.report import report, PATH


def prepare(folder):
    rows = [json.loads(line) for line in (folder/'raw').read_text().splitlines()]
    with (folder/'events').open('w') as stream:
        for row in rows:
            if 'name' in row:
                row['arm'] = row['k']
            print(json.dumps(row),file=stream)


def export(folder):
    rows = [json.loads(line) for line in (folder/'raw').read_text().splitlines()]
    buffers = {}
    for line in (folder/'buffers').read_text().splitlines():
        name,text = line.split(':',1)
        buffers.setdefault(name,[]).append(text.split(' I ')[-1])
    data = dict(rows=rows,buffers=buffers,additional=json.loads((folder/'grades.json').read_text()))
    print(report(**data))
    PATH.parent.mkdir(parents=True,exist_ok=True)
    with PATH.open('x') as stream:
        json.dump(data,stream,indent=2)
        stream.write('\n')


if __name__ == '__main__':
    {'prepare':prepare,'export':export}[sys.argv[1]](Path(sys.argv[2]))
