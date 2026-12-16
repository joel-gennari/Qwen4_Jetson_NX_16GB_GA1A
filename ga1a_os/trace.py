"""Account for complete boost72 passes in a single serial Nsight CUDA node trace."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
from statistics import median

LOGITS = 5 * 248320 * 4
PHASES = ('inject', 'draft', 'target')
DIRECTIONS = {1: 'H2D', 2: 'D2H', 8: 'D2D'}
TYPES = {8: 'Q8_0', 12: 'Q4_K', 13: 'Q5_K', 14: 'Q6_K', 16: 'IQ2_XXS',
         17: 'IQ2_XS', 22: 'IQ2_S', 29: 'IQ1_M'}


def kernel_names(db):
    """Keep short symbols and the first ggml_type only, never full signatures."""
    names = {}
    for key, short, full in db.execute("""
            SELECT DISTINCT k.demangledName, s.value, f.value
            FROM CUPTI_ACTIVITY_KIND_KERNEL k
            JOIN StringIds s ON s.id=k.shortName
            JOIN StringIds f ON f.id=k.demangledName"""):
        name = short if re.fullmatch(r'\w{1,80}', short, re.ASCII) else 'other'
        match = re.search(r'\(ggml_type\)(\d+)', full)
        if match and int(match[1]) in TYPES:
            name += '/' + TYPES[int(match[1])]
        names[key] = name
    return names


def summarize(db, logits_bytes=LOGITS):
    """Use the end of one target readback to the end of the next. Ignore partial edges."""
    if logits_bytes <= 0:
        raise ValueError('Invalid logits size')
    boundaries = db.execute("""
        SELECT end,globalPid,deviceId FROM CUPTI_ACTIVITY_KIND_MEMCPY
        WHERE copyKind=2 AND bytes=? ORDER BY end""", (logits_bytes,)).fetchall()
    if len(boundaries) < 2:
        raise ValueError('Need at least two target readbacks. Check D2H sizes and capture window.')
    markers = [end for end, _, _ in boundaries]
    device_key = boundaries[0][1:]
    if any(row[1:] != device_key for row in boundaries):
        raise ValueError('Target readbacks span multiple processes/devices')
    start, stop = markers[0], markers[-1]
    for name in ('CUPTI_ACTIVITY_KIND_MEMSET', 'CUPTI_ACTIVITY_KIND_MEMCPY2'):
        if db.execute('SELECT 1 FROM sqlite_master WHERE name=?', (name,)).fetchone():
            if db.execute(f'SELECT 1 FROM {name} WHERE end>? AND start<? LIMIT 1', (start, stop)).fetchone():
                raise ValueError('Unsupported extra CUDA activity')

    api, sync = {}, []
    for left, right, call, name in db.execute("""
            SELECT r.start, r.end, r.correlationId, s.value
            FROM CUPTI_ACTIVITY_KIND_RUNTIME r LEFT JOIN StringIds s ON s.id=r.nameId
            WHERE r.start < ? ORDER BY r.start""", (stop,)):
        if call in api or not name or right <= left:
            raise ValueError('Missing or ambiguous CUDA API record')
        api[call] = left, name
        if name.startswith(('cudaEventSynchronize', 'cudaStreamSynchronize', 'cudaDeviceSynchronize')):
            if right > start:
                if sync and left <= sync[-1][1]:
                    sync[-1] = sync[-1][0], max(sync[-1][1], min(stop, right))
                else:
                    sync.append((max(start, left), min(stop, right)))

    names = kernel_names(db)
    total, counts, time, transfers = Counter(), Counter(), Counter(), Counter()
    spans, graph_counts, edges = [], Counter(), Counter()
    previous = start
    prev_label = f'D2H_{logits_bytes}'
    computing = False
    direct = 0
    direct_passes = []
    phase, moe, index, sync_gap = -1, 0, 0, 0
    launches = [set() for _ in PHASES]
    for left, right, call, pid, device, kernel, kind, size in db.execute("""
            SELECT start,end,correlationId,globalPid,deviceId,demangledName,NULL,NULL
            FROM CUPTI_ACTIVITY_KIND_KERNEL WHERE end>?1 AND start<?2
            UNION ALL
            SELECT start,end,correlationId,globalPid,deviceId,NULL,copyKind,bytes
            FROM CUPTI_ACTIVITY_KIND_MEMCPY WHERE end>?1 AND start<?2 ORDER BY 1""", (start, stop)):
        if (pid, device) != device_key or left < previous or right <= left:
            raise ValueError('Overlapping activity or multiple processes/devices')
        if call not in api or api[call][0] > left:
            raise ValueError('Uncorrelated GPU activity')
        submitted, api_name = api[call]
        in_graph = api_name.startswith('cudaGraphLaunch')
        before = max(0, submitted - previous)
        total['gap_before_api'] += before
        total['gap_after_api_start'] += left - previous - before
        while index < len(sync) and sync[index][0] < left:
            a, b = sync[index]
            sync_gap += max(0, min(left, b) - max(previous, a))
            if b > left:
                break
            index += 1

        # A shape change can use ordinary CUDA launches between graph passes.
        # Only explicit host transfers separate the three compute sequences.
        compute = in_graph or kind is None or kind == 8
        if compute:
            if not computing:
                phase += 1
            if phase >= len(PHASES):
                raise ValueError('Too many compute sequences between target readbacks')
            if in_graph:
                launches[phase].add(call)
        duration = right - left
        if kind is None:
            if kernel not in names or not (in_graph or api_name.startswith('cudaLaunchKernel')):
                raise ValueError('Expected a named graph or direct kernel')
            direct += int(not in_graph)
            name = names[kernel]
            if name == 'topk_moe_cuda':
                if phase != 2:
                    raise ValueError('Unexpected expert routing outside target')
                moe += 1
            key = PHASES[phase], name
            counts[key] += 1
            time[key] += duration
            total[PHASES[phase]] += duration
            label = PHASES[phase] + '_compute'
        else:
            if kind not in DIRECTIONS or size <= 0:
                raise ValueError('Unexpected transfer')
            total['graph_copies' if in_graph else 'explicit_copies'] += duration
            transfers[DIRECTIONS[kind]] += size
            label = f'{DIRECTIONS[kind]}_{size}'
            if kind == 2 and size == logits_bytes:
                if in_graph or phase != 2 or moe != 40 or not computing:
                    raise ValueError(f'Expected three compute groups then logits, observed {phase+1} groups and {moe} expert routing calls')
                spans.append(right - markers[len(spans)])
                if direct:
                    direct_passes.append(dict(pass_number=len(spans), direct_kernels=direct,
                                              ms=round(spans[-1]/1e6, 6)))
                    direct = 0
                graph_counts[tuple(map(len, launches))] += 1
                launches = [set() for _ in PHASES]
                phase, moe = -1, 0
        # These are observed neighbours, not a diagnosis of why the CPU took time.
        if before:
            edges[prev_label, label] += before
        computing, previous, prev_label = compute, right, label

    n = len(spans)
    if n != len(markers)-1 or sum(total.values()) != stop-start:
        raise ValueError('Incomplete pass accounting')

    def ms(ns):
        return round(ns / (n * 1e6), 6)

    ranked = sorted(time, key=time.get, reverse=True)
    return dict(passes=n, direct_passes=direct_passes, logits_bytes=logits_bytes, ms_per_pass=ms(stop-start),
                median_ms=round(median(spans)/1e6, 6),
                exclusive_ms_per_pass={k:ms(v) for k,v in total.items()},
                gap_before_api_edges=[dict(previous=a, following=b, ms_per_pass=ms(t))
                                      for (a,b),t in edges.most_common()],
                sync_overlap_ms_per_pass=dict(total=ms(sum(b-a for a,b in sync)), during_gaps=ms(sync_gap)),
                copy_bytes_per_pass={k:round(v/n, 2) for k,v in transfers.items()},
                graph_launches=[dict(zip(PHASES, shape), passes=count) for shape,count in graph_counts.items()],
                kernels={p:[dict(name=k[1], calls=counts[k], ms_per_pass=ms(time[k]))
                            for k in ranked if k[0] == p] for p in PHASES})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database', type=Path)
    parser.add_argument('--logits-bytes', type=int, default=LOGITS)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        print(json.dumps(summarize(db, args.logits_bytes), indent=2))
