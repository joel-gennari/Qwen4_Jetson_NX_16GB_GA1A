"""Guarded single-slot capacity and recall screen. Keep logs in the private job."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path.home()/"qwen4"
WEIGHTS = {
    "qwen4": {
        "models/Qwen4-35B-A3B-UD-IQ1_M-00001-of-00002.gguf":
            "0853d8fb30bf39283ae641ace1a882db3525618c7a3e08c0dd56c9d4655810fe",
        "models/ple-IQ4_NL.gguf": "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4",
    },
    "ista": {
        "ista96/Qwen4-35B-A3B-GSQ-RCO-IQ2_S-00001-of-00002.gguf":
            "d7d93422aa6c6dc9b98aec2e641f4d623c01345e51a7252056694c794e09af11",
        "ista96/Qwen4-35B-A3B-GSQ-RCO-IQ2_S-00002-of-00002.gguf":
            "7acac59cc1bc60d702b85cb99bee81f9912a011b91e6051f836af5d45f70ad49",
    },
}


def verify(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 << 20), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError("weight verification failed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stress", action="store_true")
    stress = parser.parse_args().stress
    lab = Path.cwd()
    job = Path(os.environ["TMPDIR"])
    if job.parent.parent != lab or not (job/"guard.csv").exists() or "GA1A_HKV_DIR" in os.environ:
        raise ValueError("requires a fresh guarded job")
    exe = job/"probe"
    subprocess.run(["g++", "-O2", "-std=c++17", "-Isrc/include", "-Isrc/ggml/include",
                    "horizonkv/probe.cpp", "-Lbuild/bin", "-lllama", "-lggml", "-lggml-base",
                    "-lggml-cpu", "-o", exe], check=True)
    for model, files in WEIGHTS.items():
        for name, digest in files.items():
            verify(ROOT/name, digest)
        print("verified", model, flush=True)
        if stress:
            for pair in range(3):
                arms = ("control", "shared") if pair != 1 else ("shared", "control")
                data = {mode: run_arm(job, exe, files, model, mode, 128, pair) for mode in arms}
                ratio, matches = compare(data["control"], data["shared"])
                print(model, "pair", pair, "decode_ratio", round(ratio, 4), "matches", matches, flush=True)
                if ratio > 2 or matches < 90:
                    print("stop early", model, flush=True)
                    break
            continue
        # Isolate decoded LRU reuse first, then sharing, then change batch.
        cases = [("shared", 8), ("control", 128), ("shared", 128)]
        if model == "qwen4":
            cases.insert(0, ("decoded", 8))
        for mode, batch in cases:
            run_arm(job, exe, files, model, mode, batch)


def validate(text, mode, count):
    sizes = re.findall(r"llama_kv_cache: size =\s+([0-9.]+) MiB", text)
    if sizes != (["160.00", "40.00"] if mode == "control" else ["0.02", "40.00"]):
        raise ValueError(f"unexpected cache allocations {sizes}")
    if not re.search(r"CUDA0 compute buffer size =\s+[1-9]", text):
        raise ValueError("missing CUDA allocation")
    rows = re.findall(r"HKV cells=(\d+) reads=(\d+) pages=(\d+)", text)
    if mode == "control":
        if rows:
            raise ValueError("paging enabled in control")
    elif len(rows) != 10 or any(int(c) != count or int(r) < 1 or not 1 <= int(p) <= 512 for c,r,p in rows):
        raise ValueError("incomplete pager activity")
    return sum(int(r) for _,r,_ in rows)


def compare(control, paged):
    a, b = control["predictions"], paged["predictions"]
    if len(a) != 96 or len(b) != 96 or min(control["decode_s"], paged["decode_s"]) <= 0:
        raise ValueError("incomplete stress run")
    return paged["decode_s"]/control["decode_s"], sum(x == y for x, y in zip(a, b))


def run_arm(job, exe, files, model, mode, batch, pair=None):
    env = dict(os.environ, GA1A_HKV_STATS="1")
    length = 2304 if pair is None else 4096
    if pair is not None:
        env["HKV_STRESS"] = "1"
    start = len((job/"guard.csv").read_text().splitlines())
    with tempfile.TemporaryDirectory(dir=job) as scratch:
        if mode != "control":
            env["GA1A_HKV_DIR"] = scratch
        if mode == "decoded":
            env["GA1A_HKV_PER_QUERY"] = "1"
        suffix = "" if pair is None else f"-{pair}"
        log = job/f"{model}-{mode}-{batch}{suffix}.log"
        with log.open("x") as stream:
            result = subprocess.run([exe, *(ROOT/name for name in files), model, "8192", str(length), str(batch)],
                                    stderr=stream, stdout=subprocess.PIPE, text=True,
                                    env=env, check=True, timeout=360)
        metrics = json.loads(result.stdout)
        metrics["reads"] = validate(log.read_text(), mode, length + metrics["tokens"])
        samples = list(csv.reader((job/"guard.csv").read_text().splitlines()[start:]))
        metrics["min_mib"] = min(int(row[5]) for row in samples)
        metrics["max_c"] = max(float(row[4]) for row in samples)
        public = {key: value for key, value in metrics.items() if key != "predictions"}
        print(model, mode, batch, json.dumps(public, sort_keys=True), flush=True)
        if pair is not None:
            return metrics
        if not metrics["exact"]:
            raise ValueError("recall failed")


if __name__ == "__main__":
    main()
