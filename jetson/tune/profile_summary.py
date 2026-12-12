"""Aggregate only timestamps and kernel names from a private Nsight export."""
from pathlib import Path
import sqlite3
import sys

db=Path(sys.argv[1]).resolve()
conn=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)
cur=conn.cursor()
col={r[1] for r in cur.execute('PRAGMA table_info(CUPTI_ACTIVITY_KIND_KERNEL)')}
if not {'start','end','shortName','demangledName'} <= col:
    raise SystemExit('No CUDA kernel trace in this capture')
def aggregate(field):
    rows=cur.execute(f"""SELECT s.value, count(*), sum(k.end-k.start)
        FROM CUPTI_ACTIVITY_KIND_KERNEL k JOIN StringIds s ON k.{field}=s.id
        GROUP BY 1 ORDER BY 3 DESC""").fetchall()
    total=sum(x[2] for x in rows)
    print('symbol','calls','ms','pct_kernel_time',sep='\t')
    for key,count,ns in rows:
        print(key,count,round(ns/1e6,3),round(100*ns/total,2),sep='\t')
aggregate('demangledName' if '--full' in sys.argv else 'shortName')
