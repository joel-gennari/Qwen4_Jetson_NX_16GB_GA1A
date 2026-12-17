"""Bounded GPU timeline. Only labels from this allowlist enter public evidence."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys

from jetson.ista97.report import read
from jetson.ista99.report import guard, require

EXPECTED = dict(grouped15=15, iq1_gate=3, gate100=9, gate102=7, gate105=3, gate122=3,
                down71=22, down98=16, down121=2, dense106=80, dense118=36,
                moe_weighted_reduction_f32=40, topk_moe_cuda=40, output=1)
OTHER = {'gated_delta_net_cuda','mul_mat_q_few','mul_mat_vec_q','mul_mat_f',
         'quantize_mmq_few_q8_1','quantize_q8_1','k_set_rows','rms_norm_f32',
         'top_k_radix_init','dsv4_hc_post','mul_mat_vec_q_moe','single2048'}


BOUNDARIES = ('readback 40 KiB → upload 40 KiB', 'k_set_rows → upload 40 KiB')
FORMATS = {8:'Q8_0', 12:'Q4_K', 13:'Q5_K', 14:'Q6_K'}


def timeline(rows, transfers, runtime=()):
    totals, calls, gaps, boundaries = Counter(), Counter(), Counter(), Counter()
    launches, durations = Counter(), Counter()
    api = {key:Counter() for key in BOUNDARIES}
    require(all(a < b for a,b in runtime) and
            all(a[1] <= b[0] for a,b in zip(runtime,runtime[1:])), 'Overlapping or invalid API calls')
    markers = [k.start for k in rows if k.name=='top_k_radix_init']
    n = len(markers)-1
    require(n>=10,'Insufficient complete intervals')
    complete = 0
    for left,right in zip(markers,markers[1:]):
        events = []
        counts = Counter()
        for r in rows:
            if not left <= r.start < right:
                continue
            label = 'output' if r.name=='mul_mat_q_few' and r.gx==15520 else r.name
            if label == 'mul_mat_q_few':
                kind = re.match(r'void mul_mat_q_few<\(ggml_type\)(\d+),',r.symbol)
                require(kind and int(kind[1]) in FORMATS and r[5:]==(1,1,32,4,1),
                        'Unexpected dense kernel')
                shape = f'{FORMATS[int(kind[1])]} grid X {r.gx}'
                launches[shape] += 1
                durations[shape] += r.end-r.start
            if label not in EXPECTED and label not in OTHER:
                label = 'other kernels'
            counts[label] += 1
            events.append((r.start,r.end,label))
        require(counts['output']==1 and not counts['mul_mat_vec_q_moe'], 'Unexpected verification path')
        require(all(counts[k]<=v for k,v in EXPECTED.items()),'Unexpected dispatch totals')
        complete += all(counts[k]==v for k,v in EXPECTED.items())
        for t,end,kind,size in transfers:
            if left<=t<right:
                label = {1:'upload',2:'readback',8:'device copy'}.get(kind,'other copy')
                if size==40960 and kind in (1,2):
                    label += ' 40 KiB'
                events.append((t,end,label))
        prev, last = 'start', left
        for t,end,label in sorted(events):
            require(left<=t<end<=right,'Activity crosses interval')
            totals[label] += end-t
            calls[label] += 1
            if t>last:
                key = f'{prev} → {label}'
                gaps[key] += t-last
                boundaries[key] += 1
                if key in api and runtime:
                    # Clip synchronization calls already in flight when the GPU work ends.
                    overlap = sum(max(0,min(end_api,t)-max(start_api,last))
                                  for start_api,end_api in runtime)
                    api[key]['inside_runtime_ms'] += overlap
                    api[key]['outside_runtime_ms'] += t-last-overlap
            if end>last:
                last,prev = end,label
        gaps['interval tail'] += right-last
        boundaries['interval tail'] += 1

    def ms(value):
        return round(value/(n*1e6),5)
    elapsed = markers[-1]-markers[0]
    return dict(intervals=n, all_expected=complete, elapsed_ms=ms(elapsed),
                unrecorded_ms=ms(sum(gaps.values())),
                overlap_ms=ms(sum(totals.values())+sum(gaps.values())-elapsed),
                missing={k:n*v-calls[k] for k,v in EXPECTED.items() if calls[k]!=n*v},
                dense_groups={k:dict(ms=ms(t),calls=launches[k]) for k,t in durations.most_common()},
                host_gap_breakdown={k:{name:ms(t) for name,t in counter.items()}
                                    for k,counter in api.items() if counter},
                recorded={k:dict(ms=ms(t),calls=calls[k]) for k,t in totals.most_common()},
                gaps={k:dict(ms=ms(t),count=boundaries[k]) for k,t in gaps.most_common()
                      if 'upload 40 KiB' in k or ms(t)>=.01})


def report(private,root):
    require(all((root/name).read_text().strip()=='0' for name in ('exit','0.exit')), 'Incomplete run')
    control = root.parents[1]/'lab-124/ista124/pairs'
    cfg = json.loads((control/'1.json').read_text())
    del cfg['startup_s'],cfg['block']
    cfg['mode'] = 'tuned'
    task = json.loads((control/'1.jsonl').read_text().splitlines()[1])
    receipt = json.loads((root/'0.json').read_text())
    smoke = json.loads((root/'0.jsonl').read_text())
    require(all(receipt[k]==v for k,v in cfg.items()) and receipt['profile_exit']==0
            and receipt['prompt_sha256']==task['prompt_sha256'] and receipt['route']==task['route']
            and receipt['generation']['first_s']<receipt['delay']
            and receipt['generation']['last_s']>=receipt['delay']+receipt['duration']-.5
            and smoke['correct'] and smoke['finish']=='stop','Unmatched profile')
    path = private/'0.sqlite'
    conn = sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        copies = list(conn.execute('SELECT start,end,copyKind,bytes FROM CUPTI_ACTIVITY_KIND_MEMCPY'))
        require(conn.execute('SELECT count(DISTINCT globalTid),max(abs(returnValue)) '
                             'FROM CUPTI_ACTIVITY_KIND_RUNTIME').fetchone()==(1,0),
                'Expected a single successful CUDA runtime thread')
        runtime = list(conn.execute('SELECT start,end FROM CUPTI_ACTIVITY_KIND_RUNTIME ORDER BY start'))
        uploads = list(conn.execute("""SELECT m.start,r.start,s.value FROM CUPTI_ACTIVITY_KIND_MEMCPY m
            LEFT JOIN CUPTI_ACTIVITY_KIND_RUNTIME r ON m.correlationId=r.correlationId
            LEFT JOIN StringIds s ON r.nameId=s.id WHERE m.bytes=40960 AND m.copyKind=1"""))
        require(uploads and all(start is not None and start<=gpu and name.startswith('cudaMemcpyAsync_')
                                for gpu,start,name in uploads), 'Unresolved 40 KiB upload')
    finally:
        conn.close()
    return dict(sqlite_sha256=sha256(path.read_bytes()).hexdigest(),verify=guard(root/'verify.csv'),
                guard=guard(root/'0.csv'),**timeline(read(path),copies,runtime))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
