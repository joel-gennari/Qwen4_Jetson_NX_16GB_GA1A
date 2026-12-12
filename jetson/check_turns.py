"""Smoke test the chat route with successive requests and short synthetic conversations."""
import json
from pathlib import Path
import urllib.request

log = Path(Path("logs/latest").read_text().strip())
pid = Path("logs/server.pid").read_text().strip()
for question, expected, mode in [
    ("Update the function above.", "edits", None),
    ("Create a new function to update records.", "coding", None),
    ("Please improve this code.", "edits", None),
    ("Explain how to refactor this.", "coding", None),
    ([{"type": "text", "text": "Refactor it."}], "edits", None),
    ("Create something.", "edits", "edits"),
    ("Refactor the code.", "coding", "coding"),
]:
    messages = [{"role":"user", "content":"Refactor the example."},
                {"role":"assistant", "content":"def square(x): return x*x"},
                {"role":"user","content":question}]
    body = dict(model="qwen4",messages=messages,temperature=0,max_tokens=2,cache_prompt=True)
    if mode:
        body["qwen4_mode"] = mode
    offset = log.stat().st_size
    req = urllib.request.Request("http://127.0.0.1:8094/v1/chat/completions",
                                 json.dumps(body).encode(),{"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=90) as resp:
        result = json.load(resp)
    with log.open('rb') as f:
        f.seek(offset)
        routes = [line.split(b"qwen4_route=")[1].split()[0].decode() for line in f if b"qwen4_route=" in line]
    print(json.dumps(dict(question=question,mode=mode,expected=expected,routes=routes,pid=pid)),flush=True)
    if routes != [expected] or pid != Path("logs/server.pid").read_text().strip() or not result.get("choices"):
        raise RuntimeError("Route, server PID or response check failed")
