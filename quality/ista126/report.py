"""Match stripped visible answers to the frozen specialist grading receipts."""
import json
from pathlib import Path
import sys

from jetson.ista99.report import guard, require

RESULTS = Path(__file__).resolve().parents[2]/'results'
ORIGINAL = RESULTS/'2026-12-17/lab-114/repairs'
BUILD = RESULTS/'2026-12-18/lab-124/ista124/pairs'


def compare(rows):
    control = list(map(json.loads,(ORIGINAL/'1.jsonl').read_text().splitlines()))
    expected = [r for r in control if r['arm'] in ('smoke','guided512')]
    grades = [g for g in json.loads((ORIGINAL/'grades.json').read_text())['ista']
              if g['arm']=='guided512']
    require(len(rows)==len(expected)==8 and len(grades)==6,'Incomplete run')
    misses = []
    for i,(old,current) in enumerate(zip(expected,rows)):
        new = current.copy()
        require(new.pop('seconds')>0 and old.pop('seconds')>0,'Invalid request duration')
        if i>=2:
            grade = grades[i-2]
            require((grade['name'], grade['answer_sha256'])==(old['name'],old['answer_sha256']),
                    'Control grades changed')
            require(0 < new.pop('generation_ms') <= current['seconds']*1000 and
                    0 <= new.pop('accepted') <= new.pop('proposed'),'Invalid decode counters')
            if not grade['solved']:
                misses.append(old['name'])
        require(new==old, 'Unmatched repair or smoke '+old['name'])
    totals = {k:sum(r[k] for r in rows[2:]) for k in
              ('generated','generation_ms','seconds','accepted','proposed')}
    tokens = totals['generated']
    return dict(matched=6, previous_solves=6-len(misses), previous_failures=misses,
                tokens=tokens, accepted=totals['accepted'], proposed=totals['proposed'],
                generation_s=round(totals['generation_ms']/1000,6), wall_s=round(totals['seconds'],5),
                generation_tps=round(tokens*1000/totals['generation_ms'],4),
                wall_tps=round(tokens/totals['seconds'],4))


def report(root):
    require(all((root/f).read_text().strip()=='0' for f in ('exit','1.exit')), 'Incomplete recovery')
    expected = json.loads((BUILD/'1.json').read_text())
    del expected['startup_s']
    expected['mode'] = 'tuned'
    cfg = json.loads((root/'1.json').read_text())
    startup = cfg.pop('startup_s')
    require(cfg==expected,'Different dispatch or configuration')
    rows = list(map(json.loads,(root/'1.jsonl').read_text().splitlines()))
    return dict(verify=guard(root/'verify.csv'), guard=guard(root/'1.csv'),
                startup_s=startup, **compare(rows))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
