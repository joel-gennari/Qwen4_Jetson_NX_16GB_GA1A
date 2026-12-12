"""Read one serial Nsight CUDA node trace and emit aggregate timings only."""
from collections import defaultdict
from contextlib import closing
from itertools import groupby, pairwise
import json
from pathlib import Path
import sqlite3
import sys
from typing import NamedTuple


class Activity(NamedTuple):
    start: int
    end: int
    call: int
    kind: str
    moe: bool


def activities(db):
    # Narrowly support the R8 capture format. Do not silently count other
    # memory operations or uncorrelated activities as gaps.
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master")}
    if any(t.startswith(('CUPTI_ACTIVITY_KIND_MEMSET', 'CUPTI_ACTIVITY_KIND_MEMCPY2'))
           for t in tables):
        raise ValueError('Unsupported extra CUDA memory activity')
    api = {}
    sync = []
    for start, end, call, name in db.execute("""
            SELECT r.start,r.end,r.correlationId,s.value
            FROM CUPTI_ACTIVITY_KIND_RUNTIME r LEFT JOIN StringIds s ON s.id=r.nameId
            ORDER BY r.start"""):
        if not name or call in api or start >= end:
            raise ValueError('Missing or ambiguous runtime call')
        api[call] = start, name.startswith('cudaGraphLaunch')
        if name.startswith(('cudaEventSynchronize', 'cudaStreamSynchronize', 'cudaDeviceSynchronize')):
            if sync and start < sync[-1][1]:
                raise ValueError('Overlapping synchronization calls')
            sync.append((start, end))

    devices = set()
    events = []
    for start, end, call, pid, device, copy, size, moe in db.execute("""
            SELECT k.start,k.end,k.correlationId,k.globalPid,k.deviceId,NULL,NULL,
                   s.value='mul_mat_vec_q_moe'
            FROM CUPTI_ACTIVITY_KIND_KERNEL k LEFT JOIN StringIds s ON k.shortName=s.id
            UNION ALL
            SELECT start,end,correlationId,globalPid,deviceId,copyKind,bytes,0
            FROM CUPTI_ACTIVITY_KIND_MEMCPY
            ORDER BY 1"""):
        devices.add((pid, device))
        if call not in api or api[call][0] > start or start >= end or moe is None:
            raise ValueError('Invalid GPU activity or missing correlation')
        if events and start < events[-1].end:
            raise ValueError('Concurrent activity requires a union-based analysis')
        if api[call][1]:
            kind = 'graph'
        elif copy in (1, 2, 8):
            kind = {1: 'H2D', 2: 'D2H', 8: 'D2D'}[copy] + '_' + str(int(size))
        else:
            raise ValueError('Expected graph nodes or explicit copies')
        events.append(Activity(start, end, call, kind, bool(moe)))
    if len(devices) != 1 or not any(e.kind == 'graph' for e in events):
        raise ValueError('Expected one process and device with graph activity')
    return events, api, sync


def overlap(gaps, sync):
    """Intersection of two sorted disjoint lists, in ns."""
    total = index = 0
    for left, right in gaps:
        while index < len(sync) and sync[index][1] <= left:
            index += 1
        i = index
        while i < len(sync) and sync[i][0] < right:
            start, end = sync[i]
            total += min(right, end) - max(left, start)
            i += 1
    return total


def summarize(db):
    events, api, sync = activities(db)
    span = events[-1].end - events[0].start

    def timing(ns):
        return dict(ms=round(ns/1e6, 6), pct=round(100*ns/span, 4))

    gaps = []
    edges = defaultdict(list)
    for a, b in pairwise(events):
        if a.end == b.start:
            continue
        gaps.append((a.end, b.start))
        if a.kind == b.kind == 'graph':
            edge = 'inside_graph' if a.call == b.call else 'between_graphs'
        else:
            edge = a.kind + '_to_' + b.kind
        # Time before the CPU *started* submitting the next GPU activity.
        edges[edge].append((b.start-a.end, max(0, api[b.call][0]-a.end)))

    def edge_totals(edge):
        entries = edges[edge]
        return dict(edge=edge, count=len(entries), **timing(sum(t for t, _ in entries)),
                    before_api_ms=round(sum(t for _, t in entries)/1e6, 6))

    gap_ns = sum(b-a for a, b in gaps)
    direct = sum(t for t, _ in edges['between_graphs'])
    # Group contiguous graph sequences only when both boundaries are observed.
    # Use a kernel family count and next transfer to distinguish the sequences.
    runs = defaultdict(list)
    for graph, group in groupby(enumerate(events), lambda x: x[1].kind == 'graph'):
        if graph:
            rows = list(group)
            i, j = rows[0][0], rows[-1][0]
            if i and j+1 < len(events):
                key = (len({e.call for _, e in rows}), sum(e.moe for _, e in rows), events[j+1].kind)
                runs[key].append(events[j].end-events[i].start)

    return dict(span_ms=span/1e6, activities=len(events), gaps=timing(gap_ns),
                direct_graph_screen_pass=100*direct >= 5*span,
                sync_within_span=timing(overlap([(events[0].start, events[-1].end)], sync)),
                sync_during_gaps=timing(overlap(gaps, sync)),
                edges=sorted((edge_totals(k) for k in edges), key=lambda row: -row['ms']),
                graph_runs=[dict(launches=n, moe_calls=m, next_copy=c, count=len(times),
                                 mean_ms=round(sum(times)/len(times)/1e6, 6), **timing(sum(times)))
                            for (n, m, c), times in sorted(runs.items())])


if __name__ == '__main__':
    path = Path(sys.argv[1]).resolve()
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
        print(json.dumps(summarize(db), indent=2))
