"""One protected real-model arm per process, with a fresh ephemeral SSD store."""
import csv
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

LENGTH = 131072 - 128


def validate(log, hybrid, end):
    sizes = re.findall(r"llama_kv_cache: size =\s+([0-9.]+) MiB", log)
    if sizes != ["1020.00" if hybrid else "1360.00", "340.00"]:
        raise ValueError(f"unexpected KV sizes {sizes}")
    if not re.search(r"CUDA0 compute buffer size =\s+[1-9]", log):
        raise ValueError("missing GPU allocation")
    rows = re.findall(r"Hybrid end=(\d+) reads=(\d+) peak=(\d+)", log)
    if len(rows) != (10 if hybrid else 0):
        raise ValueError("unexpected hybrid layer count")
    if any(int(n) != end or int(r) < 1 or not 4 <= int(p) <= 32768 for n,r,p in rows):
        raise ValueError("missing or incomplete cold history")
    return sum(int(r) for _,r,_ in rows), max((int(p) for _,_,p in rows), default=0)


def check_metrics(metrics):
    timings = [metrics[key] for key in ("prefill_s", "forced_s", "decode_s", "wall_s")]
    if (metrics["exact"] is not True or metrics["tokens"] != 6
            or not all(math.isfinite(t) and t > 0 for t in timings)
            or metrics["min_mib"] < 1200 or not 0 < metrics["max_c"] < 75):
        raise ValueError("failed recall, timing or resource check")


def main(model, mode):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from models import ROOT, WEIGHTS, verify
    if mode not in ("hybrid", "resident") or model not in WEIGHTS:
        raise ValueError("unknown long run")
    job = Path(os.environ["TMPDIR"])
    guard = job/"guard.csv"
    if job.parent.parent != Path.cwd() or not guard.exists() or "GA1A_HKV_DIR" in os.environ:
        raise ValueError("requires a guarded job")
    exe = job/"probe"
    subprocess.run(["g++", "-O2", "-std=c++17", "-Isrc/include", "-Isrc/ggml/include",
                    "horizonkv/probe.cpp", "-Lbuild/bin", "-lllama", "-lggml", "-lggml-base",
                    "-lggml-cpu", "-o", exe], check=True)
    for name, digest in WEIGHTS[model].items():
        verify(ROOT/name, digest)
    print("verified", model, mode, flush=True)
    hybrid = mode == "hybrid"
    env = dict(os.environ, HKV_HYBRID="1", GGML_NO_BACKTRACE="1", HKV_LONG_RUN="1")
    log = job/"engine.log"
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=job) as scratch, log.open("x") as stream:
        if hybrid:
            env["GA1A_HKV_DIR"] = scratch
        cmd = [exe, *(ROOT/name for name in WEIGHTS[model]), model, "131072", str(LENGTH), "128"]
        result = subprocess.run(cmd, stderr=stream, stdout=subprocess.PIPE, text=True,
                                env=env, check=True, timeout=5300)
    metrics = json.loads(result.stdout)
    metrics["wall_s"] = round(time.monotonic()-start, 2)
    samples = list(csv.reader(guard.read_text().splitlines()[1:]))
    metrics["min_mib"] = min(int(row[5]) for row in samples)
    metrics["max_c"] = max(float(row[4]) for row in samples)
    print(model, mode, json.dumps(metrics), flush=True)
    print("reads and peak", validate(log.read_text(), hybrid, LENGTH+96+metrics["tokens"]), flush=True)
    check_metrics(metrics)


if __name__ == "__main__":
    main(*sys.argv[1:])
