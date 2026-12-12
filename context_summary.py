"""Score the fixed workload separately from the long context probes."""
from pathlib import Path
from statistics import median
import json,csv,sys

def read(path):
    return list(map(json.loads,path.read_text().splitlines()))

def main(root):
    baseline='context-05/live' if root.name=='lab-06' else 'tune-04/live'
    ref=read(root.parent/baseline/('code.jsonl' if baseline=='context-05/live' else 'results.jsonl'))
    assert len(ref)==8
    print("trial","new_tps","edit_tps","new_s","edit_s","matched","stops_new","edit_ast","peak_C","min_available_MiB",sep="\t")
    for name in [baseline,*(f'{root.name}/{p.parent.name}' for p in sorted(root.glob('*/code.jsonl')))]:
        d=root.parent/name
        rows=read(d/'code.jsonl') if (d/'code.jsonl').exists() else ref
        if len(rows)<8: continue
        assert [(r['case'],r['route']) for r in rows]==[(b['case'],b['expected_route']) for b in ref]
        code,edit=([r for r in rows if r['route']==mode] for mode in ('coding','edits'))
        with d.with_suffix('.csv').open() as f:
            temps=list(csv.DictReader(f))
        rates=[median(x['timings']['predicted_per_second'] for x in group) for group in (code,edit)]
        times=[sum(x['total_s'] for x in group) for group in (code,edit)]
        print(name,*(f'{v:.2f}' for v in rates+times),sum(r['answer']==b['answer'] for r,b in zip(rows,ref)),
              sum(r['finish']=='stop' for r in code),sum(r['reference_ast'] for r in edit),
              max(float(t['max_C']) for t in temps),min(int(t['available_MiB']) for t in temps),sep='\t')

if __name__=='__main__':
    main(Path(sys.argv[1]))
