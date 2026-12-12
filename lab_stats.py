"""Pool token counts and elapsed times, including incomplete replies in the totals."""
import json
from pathlib import Path
import sys

def main(root):
    print('suite','n','stopped','tokens','decode_s','decode_tps','wall_s','overall_tps','min_tps','max_tps',sep='\t')
    for suite in ('code','sustained'):
        rows=[r for r in map(json.loads,(root/'live'/f'{suite}.jsonl').read_text().splitlines())
              if r.get('route','coding')=='coding']
        assert len(rows)==(6 if suite=='code' else 3)
        tok=sum(r['timings']['predicted_n'] for r in rows)
        seconds=sum(r['timings']['predicted_ms']/1000 for r in rows)
        wall=sum(r['total_s'] for r in rows)
        rates=[r['timings']['predicted_per_second'] for r in rows]
        print(suite,len(rows),sum(r['finish']=='stop' for r in rows),tok,
              *(f'{x:.2f}' for x in [seconds,tok/seconds,wall,tok/wall,min(rates),max(rates)]),sep='\t')

if __name__=='__main__':
    main(Path(sys.argv[1]))
