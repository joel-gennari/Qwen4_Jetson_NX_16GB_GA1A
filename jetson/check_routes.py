"""Alternate the fixed coding and editing prompts on one idle local server."""
import json
from pathlib import Path
from bench import generate
from coding import TASKS, FRESH, syntax
from edits import CASES, match_code

def edit_case(name, source, change, expected):
    prompt = f"Edit this Python module. {change} Keep all other code unchanged. Return the entire updated module in one Python block and nothing else.\n```python\n{source}\n```"
    return (name, prompt, 640, None), expected

def run():
    log = Path(Path("logs/latest").read_text().strip())
    pid = Path("logs/server.pid").read_text().strip()
    before = log.stat().st_size
    suite = [(task,None) for task in TASKS + FRESH]
    suite.insert(1,edit_case(*CASES[0]))
    suite.insert(3,edit_case(*CASES[1]))
    for task, expected in suite:
        row = generate(8094,task,0)
        row["expected_route"] = "edits" if expected else "coding"
        if expected:
            row["reference_ast"] = match_code(row["answer"], expected)
        else:
            row["syntax"] = syntax(row["answer"])
        with log.open("rb") as f:
            f.seek(before)
            routes = [line.split(b"qwen4_route=")[1].split()[0].decode() for line in f if b"qwen4_route=" in line]
            before = f.tell()
        row["route"] = routes[0] if len(routes)==1 else "unconfirmed"
        row["pid"] = Path("logs/server.pid").read_text().strip()
        print(json.dumps(row),flush=True)
        if row["route"] != row["expected_route"] or row["pid"] != pid:
            raise RuntimeError("Route or PID mismatch, or interleaved traffic")

if __name__ == "__main__":
    run()
