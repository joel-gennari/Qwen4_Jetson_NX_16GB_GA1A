"""Compare one-process benchmark records with the pre-tuning automatic profile."""
from pathlib import Path
import csv
import json
import statistics
import sys

def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def main(root):
    ref = read(root/'original/results.jsonl')
    assert len(ref)==8 and len({r['case'] for r in ref})==8
    cases=[['trial','case','route','decode_tps','elapsed_s','finish','same_answer','edit_ast']]
    print('trial','code_tps','edit_tps','code_seconds','edit_seconds','code_stops','match','edit_ast','max_C','gpu_C','min_free_MiB',sep='\t')
    for file in sorted(root.glob('*/results.jsonl')):
        if not (file.parent/'exit').exists() or (file.parent/'exit').read_text().strip()!='0':
            continue
        name=file.parent.name
        rows=read(file)
        assert [(x['case'],x['route']) for x in rows]==[(x['case'],x['expected_route']) for x in ref]
        for r,b in zip(rows,ref):
            cases.append([name,r['case'],r['route'],round(r['timings']['predicted_per_second'],3),
                          r['total_s'],r['finish'],int(r['answer']==b['answer']),r.get('reference_ast','-')])
        code,edits=([r for r in rows if r['route']==mode] for mode in ('coding','edits'))
        rates=[statistics.median(r['timings']['predicted_per_second'] for r in group) for group in (code,edits)]
        times=[sum(r['total_s'] for r in group) for group in (code,edits)]
        with (root/(name+'.csv')).open() as f:
            temps=list(csv.DictReader(f))
        print(name,*(f'{x:.2f}' for x in rates+times),sum(r['finish']=='stop' for r in code),
              sum(r['answer']==b['answer'] for r,b in zip(rows,ref)),sum(r['reference_ast'] for r in edits),
              max(float(t['max_C']) for t in temps),max(float(t['gpu_C']) for t in temps),
              min(int(t['available_MiB']) for t in temps),sep='\t')
    if '--cases' in sys.argv:
        with (root/'cases.tsv').open('w',newline='') as f:
            csv.writer(f,delimiter='\t',lineterminator='\n').writerows(cases)

if __name__=='__main__':
    main(Path(sys.argv[1]))
