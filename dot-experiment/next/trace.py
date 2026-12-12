"""Aggregate the specific kernel from a saved Nsight trace. Use read-only URI."""
from pathlib import Path
import sqlite3
import sys
db=Path(sys.argv[1]).resolve()
connection=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)
all_ns=connection.execute("SELECT SUM(end-start) FROM CUPTI_ACTIVITY_KIND_KERNEL").fetchone()[0]
print("rows calls registers shared_bytes total_ms pct_traced_kernel")
for grid,calls,regs,shared,ns in connection.execute("""
    SELECT gridX, COUNT(*), registersPerThread, dynamicSharedMemory, SUM(k.end-k.start)
    FROM CUPTI_ACTIVITY_KIND_KERNEL k JOIN StringIds s ON s.id=k.demangledName
    WHERE s.value LIKE '%mul_mat_q_few<(ggml_type)12, (int)1, (int)1, (bool)0, (bool)0>%'
    AND gridY=1 AND gridZ=1 AND blockX=32 AND blockY=4 AND blockZ=1
    GROUP BY 1,3,4 ORDER BY 5 DESC
"""):
    print(grid*16,calls,regs,shared,round(ns/1e6,3),round(100*ns/all_ns,3))
