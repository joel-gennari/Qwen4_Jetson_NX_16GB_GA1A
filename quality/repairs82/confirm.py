"""One real worker retry. Only reviewed source may reach the isolated Python grader."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

from ga1a_worker import engine
from quality.repeat81.trial import Record
from .trial import BANK, submit, inject, check


def confirm(root, model):
    if Path.cwd().resolve() in (root, *root.parents):
        raise ValueError("Use a fresh private folder")
    name = "misses"
    queue, key = submit(root, name, 0)
    if inject(queue, key, BANK[name][1])["failed"] != {"repair":["example"]}:
        raise ValueError("Seed must fail")

    def reviewed(contract, files):
        text = files["answer.py"]
        candidate = root/"candidate"
        if not candidate.exists():
            candidate.write_text(text)
        if candidate.read_text() != text:
            raise ValueError("Changed proposal")
        expected = sha256(text.encode()).hexdigest()
        for _ in range(300):
            if (root/"reviewed").exists() and (root/"reviewed").read_text().strip() == expected:
                return check(contract, files)
            time.sleep(0.5)
        raise TimeoutError("Source review required")

    engine.serve(queue, model, once=True, verifier=reviewed)
    state = engine.control(queue, key, "status")
    call, = model.calls
    if state["usage"][-1].get("repair_thinking") != 512 or call["budget"] != 512:
        raise ValueError("Expected automatic repair")
    print(json.dumps(dict(status=state["status"], attempts=state["attempts"], **call)))


if __name__ == "__main__":
    os.umask(0o077)
    confirm(Path(sys.argv[1]).resolve(), Record(int(sys.argv[2])))
