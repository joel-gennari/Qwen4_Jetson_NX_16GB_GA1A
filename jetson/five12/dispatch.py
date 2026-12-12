"""Summarize planner/consumer records without filling gaps in a CUDA trace."""
import json
from pathlib import Path
import sqlite3
from statistics import median
import sys


def inspect(db):
    # Keep all kernels when checking adjacency. Filtering by name first would
    # hide missing consumers when the next recorded kernel is a reduction.
    rows = list(db.execute("""
        SELECT k.streamId, k.start, k.end, s.value, k.gridId, k.graphNodeId
        FROM CUPTI_ACTIVITY_KIND_KERNEL k LEFT JOIN StringIds s ON k.shortName=s.id
        ORDER BY k.streamId,k.start
    """))
    if any(r[3] is None for r in rows):
        raise ValueError('Unresolved kernel symbol')
    result = {}
    for planner, consumer in [('pair_routes','reuse_down'),('plan14','grouped15')]:
        starts = [i for i,r in enumerate(rows) if r[3] == planner]
        total = sum(r[3] == consumer for r in rows)
        if not starts or not total:
            raise ValueError('Missing path '+planner)
        missing = []
        boundary = 0
        for i in starts:
            if i+1 == len(rows) or rows[i][0] != rows[i+1][0]:
                boundary += 1
                continue
            if rows[i+1][3] != consumer:
                missing.append((rows[i],rows[i+1]))
        gaps = [round((b[1]-a[2])/1000,3) for a,b in missing]
        nodes = {a[5] for a,b in missing}
        created = {r[0] for r in db.execute("""
            SELECT DISTINCT g.graphNodeId FROM CUDA_GRAPH_NODE_EVENTS g
            JOIN StringIds s ON g.nameId=s.id WHERE s.value='Graph Node Creation'
        """)}
        result[planner] = dict(planner_records=len(starts),consumer=consumer,consumer_records=total,
                               end_of_stream=boundary,unexpected_successors=len(missing),
                               next_kernels=sorted({b[3] for a,b in missing}),
                               distinct_planner_nodes_before_gaps=len(nodes),
                               grid_id_jump_two=sum(b[4]-a[4]==2 for a,b in missing),
                               intervening_node_created=sum(b[5]-a[5]==2 and a[5]+1 in created for a,b in missing),
                               gap_us_min_median_max=[min(gaps),median(gaps),max(gaps)] if gaps else [])
    return result


if __name__ == '__main__':
    with sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+'?mode=ro',uri=True) as db:
        print(json.dumps(inspect(db),indent=2))
