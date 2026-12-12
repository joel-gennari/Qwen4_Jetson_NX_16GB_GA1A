"""Use the registered automatic benchmark without touching the production log or port."""
import os
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from check_routes import TASKS,FRESH,CASES,edit_case,generate,match_code,syntax

out = Path(sys.argv[1])
log = out/'server.log'
pid = (out/'server.pid').read_text().strip()
suite = [(task,None) for task in TASKS+FRESH]
suite.insert(1,edit_case(*CASES[0]))
suite.insert(3,edit_case(*CASES[1]))
before = log.stat().st_size
for task, expected in suite:
    row = generate(18094,task,0)
    row["expected_route"] = "edits" if expected else "coding"
    if expected:
        row["reference_ast"] = match_code(row["answer"],expected)
    else:
        row["syntax"] = syntax(row["answer"])
    with log.open("rb") as f:
        f.seek(before)
        routes = [line.split(b"qwen4_route=")[1].split()[0].decode() for line in f if b"qwen4_route=" in line]
        before = f.tell()
    row["route"] = routes[0] if len(routes)==1 else "unconfirmed"
    print(json.dumps(row),flush=True)
    os.kill(int(pid),0)
    if row["route"]!=row["expected_route"]:
        raise RuntimeError("Routing changed")
