"""Aggregate a private CUDA node export, excluding partial passes on both ends."""
from collections import Counter, namedtuple
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys

Kernel = namedtuple("Kernel", "start end name symbol gx gy gz bx by bz")
FORMATS = {16: "IQ2_XXS", 17: "IQ2_XS", 18: "IQ3_XXS", 19: "IQ1_S", 21: "IQ3_S", 22: "IQ2_S"}
EXPECTED = {
    "control": {"down": {"IQ2_XXS": 8, "IQ2_XS": 24, "IQ2_S": 8},
                "gate_up": {"IQ1_M": 8, "IQ2_XXS": 32}},
    "tuned": {"down": {"IQ2_XXS": 3, "IQ2_XS": 10, "IQ2_S": 9, "IQ3_XXS": 2, "IQ3_S": 16},
              "gate_up": {"IQ1_M": 3, "IQ2_XXS": 15, "IQ2_XS": 9, "IQ2_S": 3, "IQ1_S": 3, "IQ3_S": 7}},
}


def read(path):
    conn = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)
    try:
        rows = conn.execute("""SELECT k.start,k.end,s.value,d.value,
            k.gridX,k.gridY,k.gridZ,k.blockX,k.blockY,k.blockZ
            FROM CUPTI_ACTIVITY_KIND_KERNEL k
            JOIN StringIds s ON k.shortName=s.id JOIN StringIds d ON k.demangledName=d.id
            ORDER BY k.start""")
        records = [Kernel(*row) for row in rows]
        if len(records) != conn.execute("SELECT count(*) FROM CUPTI_ACTIVITY_KIND_KERNEL").fetchone()[0]:
            raise ValueError("Unresolved kernel name")
        return records
    finally:
        conn.close()


def expert(r):
    """Match only qualified geometry and the exact template of the generic kernels."""
    dims = r[4:]
    if r.name in ("grouped15", "iq1_gate") and dims == (64, 8, 5, 32, 4, 1):
        return "gate_up", "IQ2_XXS" if r.name == "grouped15" else "IQ1_M"
    if r.name == "down71":
        m = re.match(r"void down71<\(ggml_type\)(\d+),", r.symbol)
        if m and int(m[1]) in (16, 17, 22):
            x, y = (16, 8) if int(m[1]) == 16 else (32, 4)
            if dims == (x, 40, 1, 32, y, 1):
                return "down", FORMATS[int(m[1])]
    if r.name == "mul_mat_vec_q_moe":
        m = re.match(r"void mul_mat_vec_q_moe<\(ggml_type\)(\d+), \(int\)2, \(bool\)([01]),", r.symbol)
        if m and dims == (256 if m[2] == "1" else 1024, 8, 1, 32, 5, 1):
            return "gate_up" if m[2] == "1" else "down", FORMATS[int(m[1])]
    raise ValueError("Unknown expert launch")


def phases(rows, mode):
    if any(r.end <= r.start for r in rows) or any(a.end > b.start for a, b in zip(rows, rows[1:])):
        raise ValueError("Revisit timing for overlapping or invalid nodes")
    markers = [i for i, r in enumerate(rows) if r.name == "top_k_radix_init"]
    n = len(markers)-1
    if n < 2:
        raise ValueError("Need repeated complete passes")
    with (Path(__file__).resolve().parents[2]/"ista/layers.csv").open() as f:
        layers = [row for row in csv.DictReader(f) if row["role"] == "decoder"]
    times, observed, missing, dense, dense_calls = (Counter() for _ in range(5))
    missing_layers = Counter()
    for left, right in zip(markers, markers[1:]):
        part = rows[left:right]
        start = [i for i, r in enumerate(part) if r.name == "topk_moe_cuda"]
        end = [i for i, r in enumerate(part) if r.name == "moe_weighted_reduction_f32"]
        head = [i for i, r in enumerate(part) if r.gx == 15520 and r.name in ("stripe2048", "mul_mat_q_few")]
        if len(start) != 40 or len(end) != 40 or len(head) != 1 or head[0] <= end[-1]:
            raise ValueError("Incomplete pass")
        h, = head
        times["pass"] += rows[right].start - part[0].start
        times["output_projection"] += part[h].end-part[h].start
        times["post_head_to_radix"] += rows[right].start-part[h].end
        times["summed_kernels"] += sum(r.end-r.start for r in part)
        for r in part:
            if r.name == "mul_mat_vec_q":
                typ = int(re.search(r"\(ggml_type\)(\d+)", r.symbol)[1])
                key = {8: "Q8_0", 23: "IQ4_XS"}[typ] + f" grid_x={r.gx}"
                dense[key] += r.end-r.start
                dense_calls[key] += 1
        counts = Counter()
        for layer, (a, b) in enumerate(zip(start, end)):
            if not a < b < (start[layer+1] if layer < 39 else h):
                raise ValueError("Misaligned router and reduction")
            times["router_to_reduction"] += part[b].start-part[a].end
            seen = {}
            for r in part[a+1:b]:
                if r.name in ("quantize_q8_1", "pair_routes", "plan14"):
                    continue
                op, typ = expert(r)
                if op in seen:
                    raise ValueError("Duplicate operator")
                seen[op] = typ
                if mode == "tuned" and layers[layer]["gate" if op == "gate_up" else op] != typ:
                    raise ValueError("Wrong ISTA layer format")
                times[op] += r.end-r.start
                key = (op, typ)
                counts[key] += 1
                observed[key] += r.end-r.start
            for op in ("gate_up", "down"):
                if op not in seen:
                    missing_layers[f"{layer} {op}"] += 1
        required = Counter({(op, typ): count for op, items in EXPECTED[mode].items()
                            for typ, count in items.items()})
        if counts-required or sum(counts.values()) < 78:
            raise ValueError("Unexpected launches or excessive missing data")
        missing.update(required-counts)
    times["outside_router_windows"] = times["pass"]-times["router_to_reduction"]
    times["untraced"] = times["pass"]-times["summed_kernels"]

    def ms(ns):
        return round(ns/n/1e6, 4)

    return dict(passes=n, discarded_edge_nodes=markers[0]+len(rows)-markers[-1],
                ms_per_pass={k: ms(v) for k, v in times.items()},
                experts=[dict(stage=op, format=typ, expected_per_pass=required[(op, typ)],
                              missing_calls=missing[(op, typ)], recorded_ms_per_pass=ms(ns))
                         for (op, typ), ns in observed.most_common()],
                missing_calls_by_layer=missing_layers,
                dense_mmvq=[dict(variant=key, calls=dense_calls[key], recorded_ms_per_pass=ms(ns))
                            for key, ns in dense.most_common()])


def report(private, evidence):
    if (evidence/"exit").read_text().strip() != "0":
        raise ValueError("Unclean restoration")
    summary = {}
    for i, mode in enumerate(("control", "tuned")):
        if (evidence/f"{i}.exit").read_text().strip() != "0":
            raise ValueError("Bad arm exit")
        receipt = json.loads((evidence/f"{i}.json").read_text())
        smoke = json.loads((evidence/f"{i}.jsonl").read_text())
        reference = evidence.parents[1]/"lab-96/pairs"
        old = json.loads((reference/f"{i}.json").read_text())
        old.pop("block")
        task = json.loads((reference/f"{i}.jsonl").read_text().splitlines()[1])
        if (any(receipt[k] != v for k, v in old.items()) or receipt["profile_exit"] != 0
                or not smoke["correct"] or smoke["finish"] != "stop"
                or receipt["route"] != task["route"] or receipt["prompt_sha256"] != task["prompt_sha256"]):
            raise ValueError("Recheck arm identity, prompt and smoke")
        with (evidence/f"{i}.csv").open() as f:
            guard = list(csv.DictReader(f))
        peak = max(float(r["max_C"]) for r in guard)
        low = min(int(r["available_MiB"]) for r in guard)
        if peak >= 75 or low < 1200:
            raise ValueError("Guard failed")
        path = private/f"{i}.sqlite"
        summary[mode] = dict(sqlite_sha256=sha256(path.read_bytes()).hexdigest(),
                             max_C=peak, min_available_MiB=low, **phases(read(path), mode))
    return summary


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
