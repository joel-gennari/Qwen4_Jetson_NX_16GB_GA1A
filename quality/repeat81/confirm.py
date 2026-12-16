"""One fresh end-to-end run of the chosen policy. No repair replay or hints."""
import json
import os
from pathlib import Path
import sys
import time

from ga1a_worker import engine
from quality.freight80.faults import Inject
from quality.freight80.verify import verify
from .trial import Record, seed, setup


def confirm(root, model):
    if Path.cwd().resolve() in (root, *root.parents):
        raise ValueError("Choose a fresh private directory")
    root.mkdir(mode=0o700)
    folder = root / "chain_push"
    queue, key = setup(folder, 0, 512)
    start = time.monotonic()
    engine.serve(queue, Inject(seed("chain_push")), once=True, verifier=verify)
    state = engine.control(queue, key, "status")
    if state["failed"] != {"rules":["rules_1_0_identity"]}:
        raise RuntimeError("Unexpected seed verdict")
    engine.serve(queue, model, drain=True, verifier=verify)
    result = engine.control(queue, key, "status")
    print(json.dumps(dict(job=folder.name, status=result["status"], calls=model.calls,
                          failures=result["failed"], stops=result["stops"],
                          elapsed=round(time.monotonic()-start, 3))), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    confirm(Path(sys.argv[1]).resolve(), Record(int(sys.argv[2])))
