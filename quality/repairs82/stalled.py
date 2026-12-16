"""Render matched extra-call controls on fresh, forced repeated failures."""
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

from ga1a_worker import provider
from quality.repeat81.trial import Record
from .cases import BANK
from .stalls import STALLS
from .trial import prepare


def run(root, port):
    if Path.cwd().resolve() in (root, *root.parents):
        raise ValueError("Use a private directory")
    root.mkdir(mode=0o700)
    model = Record(port) if port else None
    for i, (name, ((spec, second, tests), first)) in enumerate(STALLS.items()):
        match = None
        for b in ((0,512) if i%2 == 0 else (512,0)):
            folder = root / f"{name}-{b}"
            with patch.dict(BANK, {name:(spec,first,tests)}):
                messages = prepare(folder,name,b,second)
            if match is not None and match != messages:
                raise ValueError("Mismatched messages")
            match = messages
            if model is None:
                continue
            model.calls.clear()
            start = time.monotonic()
            req = model.prepare(messages, max_tokens=2048, thinking=b)
            try:
                text, _ = model.complete(req)
            except provider.InvalidReply:
                text = ""
            (folder/"proposal").write_text(text.rstrip("\r\n")+"\n")
            stats = dict(name=name, **model.calls[0], elapsed=round(time.monotonic()-start,3))
            (folder/"stats.json").write_text(json.dumps(stats))
            print(json.dumps(stats),flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
