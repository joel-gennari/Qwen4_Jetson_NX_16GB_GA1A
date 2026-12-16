"""Post-screen comparison on the three first-repair 512 stalls only."""
from pathlib import Path
import json
import os
import sys
import time

from ga1a_worker import engine, provider
from quality.repeat81.trial import Record
from .trial import BANK, submit, inject


def prepare(root, name, previous, budget):
    repeat = budget if budget > 512 else None
    q, key = submit(root, name, 512, repeat)
    for proposal in ([BANK[name][1], previous] if repeat else [previous]):
        if inject(q, key, proposal)["failed"] != {"repair":["example"]}:
            raise ValueError("Different verifier result")
    with q.locked() as fd:
        job = q.load(fd,key)
        step, escalate = engine._ready(job)
        if not step or escalate != bool(repeat):
            raise ValueError("Unexpected policy")
        return engine._messages(job, step, q.workspace(job).read())


def run(root, pairs, port):
    if Path.cwd().resolve() in (root, *root.parents):
        raise ValueError("Use a private folder")
    root.mkdir(mode=0o700)
    model = Record(port) if port else None
    rows = json.loads((pairs/"scores.json").read_text())
    selected = [key for key, r in rows.items() if r["512"]["repeat"]]
    if selected != ["clean","peak","reachable"]:
        raise ValueError("Check submitted jobs")
    for i,name in enumerate(selected):
        previous = (pairs/(name+"-512")/"proposal").read_text()
        first = None
        for b in ((512,1024) if i%2 == 0 else (1024,512)):
            folder = root / f"{name}-{b}"
            messages = prepare(folder,name,previous,b)
            if first is not None and first != messages:
                raise ValueError("Different messages")
            first = messages
            if model is None:
                continue
            model.calls.clear()
            start = time.monotonic()
            try:
                text,_ = model.complete(model.prepare(messages, max_tokens=2048, thinking=b))
            except provider.InvalidReply:
                text = ""
            (folder/"proposal").write_text(text.rstrip("\r\n")+"\n")
            row = dict(name=name, **model.calls[0], elapsed=round(time.monotonic()-start,3))
            (folder/"stats.json").write_text(json.dumps(row))
            print(json.dumps(row),flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), int(sys.argv[3]))
