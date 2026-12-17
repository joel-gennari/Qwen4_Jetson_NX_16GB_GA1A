"""Rehash every pinned model with bounded memory using accelerated hashlib."""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

def verify(target, manifest):
    for line in manifest.read_text().splitlines():
        digest, name = line.split()
        h = hashlib.sha256()
        with (target/name).open("rb") as f:
            for block in iter(lambda: f.read(4 << 20), b""):
                h.update(block)
        if h.hexdigest() != digest:
            raise ValueError(name)
        print(name, "OK", flush=True)


if __name__ == "__main__":
    verify(ROOT/"ista96", HERE/"weights.sha256")
    verify(ROOT, HERE/"control.sha256")
