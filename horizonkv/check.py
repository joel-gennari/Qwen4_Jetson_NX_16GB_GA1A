"""Exercise a disposable build with deterministic synthetic tensors and logits."""
import argparse
import math
import os
import re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def allocations(log, paged):
    sizes = re.findall(r"llama_kv_cache: size =\s+([0-9.]+) MiB", log)
    expected = ["0.00" if paged else "8.00", "2.00"]
    if sizes != expected:
        raise ValueError(f"unexpected K/V and indexer sizes {sizes}, wanted {expected}")


def compare(control, candidate, steps):
    expected = steps * 256
    if len(control) != expected or len(candidate) != expected:
        raise ValueError("incomplete graph run")
    if not all(math.isfinite(x) for row in (control, candidate) for x in row):
        raise ValueError("nonfinite logits")
    norm = sum(x*x for x in control)
    if not norm:
        raise ValueError("empty signal")
    relative = math.sqrt(sum((x-y)**2 for x, y in zip(control, candidate)) / norm)
    matches = 0
    for i in range(0, expected, 256):
        cells = range(i, i+256)
        matches += max(cells, key=control.__getitem__) == max(cells, key=candidate.__getitem__)
    if relative >= 0.01 or matches < 0.98 * steps:
        raise ValueError(f"synthetic graph drift {matches}/{steps}, relative L2 {relative}")
    print(f"graph steps={steps} matches={matches} relative_L2={relative:.8f}")


def run(root, build, tmp, extended, cuda):
    if (root / "src/hkv.h").read_bytes() != (HERE / "hkv.h").read_bytes():
        raise ValueError("rebuild with the current pager")
    lib = build / "bin"
    env = dict(os.environ, GGML_NO_BACKTRACE="1")
    for key in ("HKV_HYBRID", "GA1A_HKV_DIR", "HKV_LONG", "HKV_CUDA", "HKV_WIDE", "GA1A_HKV_PER_QUERY"):
        env.pop(key, None)
    if cuda:
        env["HKV_CUDA"] = "1"
    if extended:
        env["HKV_LONG"] = "1"
    candidate = dict(env, GA1A_HKV_DIR=str(tmp))
    for name in ("test", "smoke"):
        subprocess.run(["c++", "-std=c++17", "-O2", "-I", root / "include",
                        "-I", root / "ggml/include", HERE / (name + ".cpp"),
                        "-L", lib, "-Wl,-rpath," + str(lib), "-lllama", "-lggml",
                        "-lggml-base", "-lggml-cpu", "-o", tmp / name], check=True)
    subprocess.run([tmp / "test"], env=candidate, check=True, timeout=120)

    def logits(values):
        p = subprocess.run([tmp / "smoke"], env=values, capture_output=True,
                           text=True, timeout=900)
        if p.returncode:
            raise RuntimeError(p.stderr[-1500:])
        if cuda and not re.search(r"CUDA[0-9]+ compute buffer size =\s+[1-9][0-9.]* MiB", p.stderr):
            raise RuntimeError("no CUDA compute buffer observed")
        if "HKV_HYBRID" in values:
            if "GA1A_HKV_DIR" in values and not re.search(r"Hybrid end=\d+ reads=[1-9]", p.stderr):
                raise ValueError("missing cold reads")
        else:
            allocations(p.stderr, "GA1A_HKV_DIR" in values)
        return list(map(float, p.stdout.splitlines()))

    compare(logits(env), logits(candidate), 258 if extended else 67)
    if extended:
        # 18 batches of 128 input tokens, followed by single-token decode.
        compare(logits(dict(env, HKV_WIDE="1")), logits(dict(candidate, HKV_WIDE="1")), 19)
    if extended and cuda:
        for extra, steps in [({}, 258), ({"HKV_WIDE":"1"}, 19)]:
            a = logits(dict(env, HKV_HYBRID="1", **extra))
            b = logits(dict(candidate, HKV_HYBRID="1", **extra))
            compare(a, b, steps)
    if set(tmp.iterdir()) != {tmp / "test", tmp / "smoke"}:
        raise RuntimeError("unexpected scratch files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("build", type=Path)
    parser.add_argument("--long", action="store_true")
    parser.add_argument("--cuda", action="store_true", help="require a CUDA build and GPU graph placement")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="hkv-check-") as folder:
        run(args.prepared.resolve(), args.build.resolve(), Path(folder).resolve(), args.long, args.cuda)
