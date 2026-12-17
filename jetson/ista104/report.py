"""Measure complete GPU intervals and resolve dense launch dimensions offline."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from jetson.ista97 import report as legacy
from jetson.ista104 import link, observe

ROOT = Path(__file__).resolve().parents[2]
DENSE = {8: "Q8_0", 23: "IQ4_XS"}
GATE_TYPES = {name: kind for kind, name in link.GATES.items()}


def projection(row, geometry):
    if row.name == "down98":
        if row[4:] != (32, 40, 1, 32, 4, 1) or "down98<(ggml_type)21," not in row.symbol:
            raise ValueError("Wrong down98 launch")
        return "down", "IQ3_S"
    if row.name in GATE_TYPES:
        if row.name not in geometry or list(row[4:]) != geometry[row.name]["dims"]:
            raise ValueError("Unexpected gate launch dimensions")
        spec = list(map(int, re.findall(r"\((?:int|bool)\)(\d+)", row.symbol.split(">")[0])))
        if spec != geometry[row.name]["spec"]:
            raise ValueError("Mismatched gate specialization")
        return "gate_up", GATE_TYPES[row.name]
    op, typ = legacy.expert(row)
    if (op == "down" and typ == "IQ3_S") or (op == "gate_up" and link.GATES.get(typ) in geometry):
        raise ValueError("Expected a specialized launch")
    return op, typ


def dense_key(row):
    if row.name == "mul_mat_vec_q":
        match = re.search(r"mul_mat_vec_q<\(ggml_type\)(8|23), \(int\)5, \(bool\)0,", row.symbol)
        if match:
            return (int(match[1]), *row[4:])
    return None


def match_dense(shapes, calls, times, n):
    by_launch = defaultdict(list)
    for shape in shapes:
        observe.validate([shape[k] for k in observe.FIELDS])
        key = (shape["type"], *(shape[k] for k in observe.FIELDS[-6:]))
        by_launch[key].append(shape)
    if not calls or calls.keys()-by_launch.keys() or {k[0] for k in calls} != DENSE.keys():
        raise ValueError("Unmatched dense CUDA launch")
    results = []
    for key in sorted(by_launch, key=lambda k: (-times[k], k)):
        matches = by_launch[key]
        status = "unobserved" if calls[key] == 0 else "unique" if len(matches) == 1 else "ambiguous"
        results.append(dict(format=DENSE[key[0]], grid=key[1:4], block=key[4:], match=status,
                            host_shapes=matches, recorded_calls=calls[key], calls_per_pass=round(calls[key]/n, 3),
                            ms_per_pass=round(times[key]/n/1e6, 4)))
    return results


def phases(rows, shapes, geometry):
    if any(r.end <= r.start for r in rows) or any(a.end > b.start for a, b in zip(rows, rows[1:])):
        raise ValueError("Overlapping or invalid kernels")
    with (ROOT/"ista/layers.csv").open() as stream:
        layers = [r for r in csv.DictReader(stream) if r["role"] == "decoder"]
    marks = [i for i, r in enumerate(rows) if r.name == "top_k_radix_init"]
    stage, visible, counts, missing = (Counter() for _ in range(4))
    calls, dense, residual = (Counter() for _ in range(3))
    n = 0
    for left, right in zip(marks, marks[1:]):
        part = rows[left:right]
        routers = [i for i, r in enumerate(part) if r.name == "topk_moe_cuda"]
        reductions = [i for i, r in enumerate(part) if r.name == "moe_weighted_reduction_f32"]
        heads = [i for i, r in enumerate(part) if r.gx == 15520 and r.name == "mul_mat_q_few"]
        if len(routers) != 40 or len(reductions) != 40 or len(heads) != 1:
            continue
        head, = heads
        if not all(a < b < c for a, b, c in zip(routers, reductions, routers[1:]+[head])):
            continue
        n += 1
        stage["pass"] += rows[right].start-part[0].start
        stage["output_projection"] += part[head].end-part[head].start
        stage["post_head_to_radix"] += rows[right].start-part[head].end
        inside = set()
        for layer, (a, b) in enumerate(zip(routers, reductions)):
            stage["router_to_reduction"] += part[b].start-part[a].end
            inside.update(range(a+1, b))
            seen = set()
            for row in part[a+1:b]:
                if row.name in ("quantize_q8_1", "pair_routes", "plan14"):
                    continue
                op, typ = projection(row, geometry)
                if op in seen or layers[layer]["gate" if op == "gate_up" else op] != typ:
                    raise ValueError("Unexpected expert projection")
                seen.add(op)
                stage[op] += row.end-row.start
                key = (op, typ, row.name)
                counts[key] += 1
                visible[key] += row.end-row.start
            for op in ("gate_up", "down"):
                if op not in seen:
                    missing[f"{layer} {op}"] += 1
        for i, row in enumerate(part):
            duration = row.end-row.start
            stage["summed_kernels"] += duration
            if i in inside or i == head:
                continue
            key = dense_key(row)
            if key:
                dense[key] += duration
                calls[key] += 1
                stage["dense_mmvq"] += duration
            else:
                residual[row.name] += duration
    if n < 2 or not {"down98", *geometry} <= {key[2] for key in counts}:
        raise ValueError("Too few complete intervals or a missing specialization")
    stage["outside_router_windows"] = stage["pass"]-stage["router_to_reduction"]
    stage["untraced"] = stage["pass"]-stage["summed_kernels"]

    def ms(ns):
        return round(ns/n/1e6, 4)

    return dict(passes=n, rejected_intervals=len(marks)-1-n, discarded_edge_nodes=marks[0]+len(rows)-marks[-1],
                ms_per_pass={k: ms(v) for k, v in stage.items()},
                dense=match_dense(shapes, calls, dense, n),
                experts=[dict(stage=k[0], format=k[1], kernel=k[2], recorded_calls=counts[k],
                              ms_per_pass=ms(v)) for k, v in visible.most_common()],
                missing_by_layer=missing,
                other_recorded_ms_per_pass={k: ms(v) for k, v in residual.most_common(12)})


def dense_only(rows, shapes, geometry):
    """Secondary analysis. Do not reconstruct a missing reduction or expert window."""
    if any(r.end <= r.start for r in rows) or any(a.end > b.start for a,b in zip(rows,rows[1:])):
        raise ValueError("Invalid CUDA timing")
    with (ROOT/"ista/layers.csv").open() as f:
        layers = [r for r in csv.DictReader(f) if r["role"] == "decoder"]
    with (ROOT/"ista/dense.csv").open() as f:
        inventory = Counter()
        for row in csv.DictReader(f):
            # Fused gate/up and the small HC down projection have separate dispatch.
            if row["format"] == "IQ4_XS" or int(row["outputs"]) in (8192,2048):
                inventory[row["format"],int(row["inputs"]),int(row["outputs"])] += int(row["count"])
    marks = [i for i,r in enumerate(rows) if r.name == "top_k_radix_init"]
    n = len(marks)-1
    if n < 2:
        raise ValueError("Too few passes")
    calls, times, missing = Counter(), Counter(), Counter()
    for start,end in zip(marks,marks[1:]):
        part = rows[start:end]
        routers = [i for i,r in enumerate(part) if r.name == "topk_moe_cuda"]
        heads = [i for i,r in enumerate(part) if r.gx == 15520 and r.name == "mul_mat_q_few"]
        if len(routers)!=40 or len(heads)!=1 or heads[0]<=routers[-1]:
            raise ValueError("Missing router or head")
        for j,(a,b) in enumerate(zip(routers,routers[1:]+heads)):
            names = {"down71","down98","grouped15","iq1_gate","mul_mat_vec_q_moe",*geometry}
            pair = [projection(r,geometry) for r in part[a:b] if r.name in names]
            if pair != [("gate_up",layers[j]["gate"]),("down",layers[j]["down"])]:
                raise ValueError("Missing or out-of-order expert kernels")
            reductions = sum(r.name == "moe_weighted_reduction_f32" for r in part[a:b])
            if reductions > 1:
                raise ValueError("Duplicate reduction")
            if not reductions:
                missing[str(j)] += 1
        sample = Counter()
        for row in part:
            key = dense_key(row)
            if key:
                sample[key] += 1
                times[key] += row.end-row.start
        records = match_dense(shapes, sample, times, 1)
        found = Counter()
        for d in records:
            if d["match"] != "unique":
                raise ValueError("Unresolved dense launch")
            shape, = d["host_shapes"]
            found[d["format"],shape["k"],shape["rows"]] += d["recorded_calls"]
        if found != inventory:
            raise ValueError("Incomplete dense launch set")
        calls.update(sample)
    return dict(analysis="secondary dense only", passes=n, missing_reductions=missing,
                dense=match_dense(shapes,calls,times,n))


def report(private, root, analysis=phases):
    def load(name):
        return json.loads((root/name).read_text())
    if any((root/f).read_text().strip() != "0" for f in ("exit", "0.exit")):
        raise ValueError("Failed profile or recovery")
    pins = link.config(**load("control.json"))
    geometry = load("geometry.json")
    if set(geometry) != {link.GATES[k] for k in pins["gates"]}:
        raise ValueError("Missing launch geometry")
    if sha256((root/"parent.sha256").read_bytes()).hexdigest() != pins["receipt"]:
        raise ValueError("Control drift")
    old, new = [{s.split()[1]: s.split()[0] for s in (root/name).read_text().splitlines()}
                for name in ("parent.sha256", "qualification.txt")]
    if any(new[k] != old[k] for k in link.headers(pins["gates"])) or old["mmvq.cu"] == new["mmvq.cu"]:
        raise ValueError("Unexpected diagnostic build")
    reference = json.loads((ROOT/"results/2026-12-17/lab-97/retry/1.json").read_text())
    meta, smoke = load("0.json"), load("0.jsonl")
    keys = ("mode", "context", "batch", "depth", "draft", "task", "prompt_sha256",
            "route", "delay", "duration", "profile_exit", "dispatch")
    if (any(meta[k] != reference[k] for k in keys) or meta["loaded"][1:] != reference["loaded"][1:]
            or not re.fullmatch(r"[a-z0-9_]+/full/candidate.so", meta["loaded"][0])
            or meta["loaded"][0] == pins["control"]+"/full/candidate.so"
            or not smoke["correct"] or smoke["finish"] != "stop" or smoke["timings"]["cache_n"]):
        raise ValueError("Recheck mappings, task or smoke")
    diag = meta["diagnostic"]
    if diag["down98"] != "iq3s mode=7" or diag["gates"] != sorted(f"{k} mode={m}" for k, m in pins["gates"].items()):
        raise ValueError("Dispatch mismatch")
    guards = {}
    for name in ("verify", "link", "0"):
        samples = list(csv.DictReader((root/f"{name}.csv").read_text().splitlines()))
        if not samples or any(int(r["available_MiB"]) < 1200 or not 0 < float(r["max_C"]) < 75 for r in samples):
            raise ValueError("Guard failure")
        guards[name] = dict(max_C=max(float(r["max_C"]) for r in samples),
                            min_MiB=min(int(r["available_MiB"]) for r in samples))
    path = private/"0.sqlite"
    return dict(sqlite_sha256=sha256(path.read_bytes()).hexdigest(), control=pins["control"], guards=guards,
                **analysis(legacy.read(path), diag["shapes"], geometry))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private",type=Path)
    parser.add_argument("evidence",type=Path)
    parser.add_argument("--dense-only",action="store_true")
    args = parser.parse_args()
    print(json.dumps(report(args.private,args.evidence,dense_only if args.dense_only else phases),indent=2))
