"""Summarize the four fixed round-2 cases and identify differences from control."""
import json
import re
from pathlib import Path
from statistics import median
import sys

BASE = ('unique','intervals','windows','groups')
EXTRA = ('runs','bisect')

def load(path):
    data = list(map(json.loads,path.read_text().splitlines()))
    rows = {x['case']: x for x in data}
    if len(data) != len(rows):
        raise ValueError(f"Duplicate cases in {path}")
    return rows

def stats(rows, labels):
    cases = [rows[name] for name in labels]
    timings = [r['timings'] for r in cases]
    rate = median(t['predicted_per_second'] for t in timings)
    wall = sum(t['predicted_n'] for t in timings) / sum(r['total_s'] for r in cases)
    accept = sum(t.get('draft_n_accepted',0) for t in timings)/max(1,sum(t.get('draft_n',0) for t in timings))
    return [f'{rate:.2f}',f'{wall:.2f}', f'{accept:.1%}', sum(r["finish"]=="stop" for r in cases), sum(r.get('syntax',False) for r in cases)]

def main(root):
    original = load(root/'control/results.jsonl')
    print('trial','median','wall','accept','complete','parse','same_code','trace','filter','prose',
          'fresh_median','six_median','six_wall','six_complete','six_parse','peak_ram_MB',sep='\t')
    for f in sorted(root.glob('*/results.jsonl')):
        if not (f.parent/'complete').exists() and not ((f.parent/'exit').is_file() and (f.parent/'exit').read_text().strip()=='0'):
            continue
        rows = load(f)
        if not all(name in rows for name in BASE + ('trace','filter','prose')):
            raise ValueError(f"Incomplete trial {f}")
        match = sum(rows[name]['answer']==original[name]['answer'] for name in BASE)
        fresh = ['-'] * 5
        if any(name in rows for name in EXTRA):
            six = stats(rows, BASE+EXTRA)
            fresh = [stats(rows,EXTRA)[0], *six[:2], *six[3:]]
        samples = f.parent / 'telemetry'
        peak = max(map(int, re.findall(r'RAM (\d+)/',samples.read_text())), default='-') if samples.exists() else '-'
        print(f.parent.name,*stats(rows,BASE),match,rows['trace']['correct'],rows['filter']['correct'],
              round(rows['prose']['timings']['predicted_per_second'],2),*fresh,peak,sep='\t')

if __name__ == '__main__':
    main(Path(sys.argv[1]))
