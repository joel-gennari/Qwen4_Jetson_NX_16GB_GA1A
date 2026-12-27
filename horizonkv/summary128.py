"""Validate two complete pairs per model and two extra hybrid windows. Publish only their aggregate counters."""
import json
from pathlib import Path
import re
import sys

from horizonkv.longrun import LENGTH, check_metrics

ORDER = [(model, mode) for modes in [("hybrid", "resident"), ("resident", "hybrid"),
                                     ("hybrid",)]
         for mode in modes for model in ("qwen4", "ista")]


def extract(lines):
    records = []
    stream = iter(lines)
    for model, mode in ORDER:
        prefix = f"{model} {mode} "
        line = next(stream, "")
        if not line.startswith(prefix):
            raise ValueError("wrong arm or order")
        metrics = json.loads(line[len(prefix):])
        if set(metrics) != {"forced_s","prefill_s","decode_s","tokens","exact","wall_s","min_mib","max_c"}:
            raise ValueError("unexpected fields")
        check_metrics(metrics)
        activity = re.fullmatch(r"reads and peak \((\d+), (\d+)\)", next(stream, "").strip())
        if not activity or next(stream, "").strip() != f"passed {model}-{mode}":
            raise ValueError("missing validation or restoration")
        reads, peak = map(int, activity.groups())
        if mode == "hybrid":
            if reads < 10 or not 4 <= peak <= 32768:
                raise ValueError("missing paging")
        elif reads or peak:
            raise ValueError("resident paging")
        records.append(dict(model=model, mode=mode, reads=reads, peak=peak, **metrics))
    if next(stream, None) is not None:
        raise ValueError("trailing data")
    return records


def summary(records):
    for model, mode in ORDER[:4]:
        selected = [r for r in records[:8] if (r["model"],r["mode"]) == (model,mode)]
        total = lambda k: sum(r[k] for r in selected)
        yield dict(model=model, mode=mode, prefill=2*LENGTH/total("prefill_s"),
                   steps=192/total("forced_s"), greedy=12/total("decode_s"),
                   wall=total("wall_s"), min_mib=min(r["min_mib"] for r in selected),
                   max_c=max(r["max_c"] for r in selected), reads=total("reads"),
                   peak=max(r["peak"] for r in selected))


if __name__ == "__main__":
    source = Path(sys.argv[1]).read_text().splitlines() if len(sys.argv)>1 else sys.stdin
    for row in summary(extract(source)):
        print(json.dumps(row))
