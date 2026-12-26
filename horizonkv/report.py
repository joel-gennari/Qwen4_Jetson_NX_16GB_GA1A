"""Read only the aggregate entries from a completed revision screen."""
import json
import math
from pathlib import Path
import sys

CASES = (("qwen4", "decoded", 8), ("qwen4", "shared", 8), ("qwen4", "control", 128),
         ("qwen4", "shared", 128), ("ista", "shared", 8), ("ista", "control", 128),
         ("ista", "shared", 128))
FIELDS = {"prefill_s", "decode_s", "tokens", "exact", "reads", "min_mib", "max_c"}


def extract(lines):
    rows = {}
    for line in lines:
        if not line.startswith(("qwen4 ", "ista ")):
            continue
        model, mode, batch, raw = line.split(" ", 3)
        case = model, mode, int(batch)
        row = json.loads(raw)
        if (case in rows or case not in CASES or set(row) != FIELDS or row["exact"] is not True
                or any(type(row[k]) not in (int, float) or not math.isfinite(row[k]) or row[k] < 0
                       for k in FIELDS - {"exact"})
                or any(type(row[k]) is not int for k in ("tokens", "reads", "min_mib"))
                or min(row["prefill_s"], row["decode_s"]) <= 0
                or row["tokens"] != 6 or row["min_mib"] < 1200 or not 0 < row["max_c"] < 75
                or (row["reads"] == 0) != (mode == "control")):
            raise ValueError("invalid measurement")
        rows[case] = row
    if tuple(rows) != CASES or not lines or lines[-1].strip() != "passed qualify":
        raise ValueError("incomplete or out-of-order run")
    return rows


def summary(rows):
    for model in ("qwen4", "ista"):
        base = rows[model, "control", 128]
        trial = rows[model, "shared", 128]
        ratios = [trial[k] / base[k] for k in ("prefill_s", "decode_s")]
        yield model, *ratios, "hold" if max(ratios) > 1.25 else "needs replication"


def stress_summary(lines):
    """Require the scheduled pair order and restoration before aggregating."""
    if not lines or lines[-1].strip() != "passed stress":
        raise ValueError("unfinished stress window")
    records = iter(line.strip() for line in lines if line.startswith(("qwen4 ", "ista ", "stop early ")))

    def take(prefix):
        line = next(records, "")
        if not line.startswith(prefix):
            raise ValueError("missing or out-of-order measurement")
        return line[len(prefix):]

    result = {}
    for model in ("qwen4", "ista"):
        arms = {"control": [], "shared": []}
        matches = 0
        for i in range(3):
            for mode in (("shared", "control") if i == 1 else ("control", "shared")):
                row = json.loads(take(f"{model} {mode} 128 "))
                if (set(row) != FIELDS - {"exact"} or row["tokens"] != 96
                        or any(type(x) not in (int, float) or not math.isfinite(x) or x < 0 for x in row.values())
                        or min(row["decode_s"], row["prefill_s"]) <= 0
                        or (row["reads"] == 0) != (mode == "control")
                        or row["min_mib"] < 1200 or not 0 < row["max_c"] < 75):
                    raise ValueError("invalid stress metrics")
                arms[mode].append(row)
            ratio = arms["shared"][-1]["decode_s"]/arms["control"][-1]["decode_s"]
            n = int(take(f"{model} pair {i} decode_ratio {round(ratio, 4)} matches "))
            if not 0 <= n <= 96:
                raise ValueError("invalid prediction count")
            matches += n
            if ratio > 2 or n < 90:
                if take(f"stop early {model}"):
                    raise ValueError("unexpected failure decision")
                break
        totals = {}
        for name, rows in arms.items():
            totals[name] = dict(decode_s=sum(r["decode_s"] for r in rows),
                                prefill_s=sum(r["prefill_s"] for r in rows),
                                min_mib=min(r["min_mib"] for r in rows),
                                max_c=max(r["max_c"] for r in rows),
                                reads=sum(r["reads"] for r in rows))
        result[model] = dict(steps=96*len(arms["control"]), matches=matches, **totals)
    if next(records, None) is not None:
        raise ValueError("unexpected trailing measurement")
    return result


if __name__ == "__main__":
    log = Path(sys.argv[1]).read_text().splitlines()
    if log and log[-1] == "passed stress":
        print(json.dumps(stress_summary(log), indent=2))
    else:
        measured = extract(log)
        for case, result in measured.items():
            print(*case, json.dumps(result, sort_keys=True))
        for name, prefill, decode, decision in summary(measured):
            print(f"{name} prefill {prefill:.2f}x decode {decode:.2f}x {decision}")
