"""Validate guard receipts in a local copy. Retain only counters and hashes."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

from jetson.stock73.report import report

ORDER = ['stock0', 'boost0', 'boost1', 'stock1', 'stock2', 'boost2']
COLUMNS = set('cache_n prompt_n prompt_ms predicted_n predicted_ms wall_s thought finish first_s '
              'draft_n routes prompt_sha256 answer_sha256 name kind engine block parsed_hash'.split())


def collect(root, out):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Overall run failed')
    if (root/'profile.before').read_bytes() != Path('jetson/profile.boost72').read_bytes():
        raise ValueError('Wrong profile')
    guards = {}
    for tag in ORDER:
        if (root/f'{tag}.exit').read_text().strip() != '0':
            raise ValueError('Incomplete arm')
        with (root/f'{tag}.csv').open() as stream:
            records = list(csv.DictReader(stream))
        peak = max(float(r['max_C']) for r in records)
        minimum = min(int(r['available_MiB']) for r in records)
        if peak >= 75 or minimum < 1200:
            raise ValueError('Guard tripped')
        maps = (root/f'{tag}.loaded').read_bytes()
        guards[tag] = dict(samples=len(records), peak_C=peak, min_MiB=minimum,
                           loaded_sha256=sha256(maps).hexdigest())
        with (root/f'{tag}.jsonl').open() as stream:
            for line in stream:
                if set(json.loads(line)) != COLUMNS:
                    raise ValueError('Unexpected fields')
    result = report(root)
    out.mkdir(mode=0o700)
    for tag in ORDER:
        name = f'{tag}.jsonl'
        (out/name).write_bytes((root/name).read_bytes())
    (out/'guards.json').write_text(json.dumps(guards, indent=2)+'\n')
    (out/'summary.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    collect(Path(sys.argv[1]), Path(sys.argv[2]))
