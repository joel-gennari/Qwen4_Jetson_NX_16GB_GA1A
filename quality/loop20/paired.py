"""Recalculate published coding scores from grades only. Never run model output."""

from collections import Counter
import json
from random import Random
from statistics import mean
from urllib.request import urlopen

TRACES = (
    "https://huggingface.co/datasets/akhilaaa3/qwen4-35b-looped-vs-stock-eval/"
    "resolve/a508dfeb056c0e4ef220e650eeb233dc67c92819/data/traces.jsonl"
)
AUTHOR = (
    "https://huggingface.co/sliderforthewin/Looped-Qwen4-35B-A3B/"
    "resolve/1574631bdf25566d969a65292cc41234da4228c8/eval_v22"
)


def records(url):
    with urlopen(url, timeout=90) as stream:
        for line in stream:
            yield json.loads(line)


def paired(stock, loop, repeats=1):
    """Each element counts successes on one problem, including all repeats."""
    if not stock or len(stock) != len(loop):
        raise ValueError("missing pairs")
    differences = [b - a for a, b in zip(stock, loop)]
    # Swap whole questions between arms under the null. For binary scores
    # this is the two-sided exact McNemar test.
    counts = Counter({0: 1})
    for change in differences:
        if change:
            counts = Counter({n + change: c for n, c in counts.items()}) + Counter(
                {n - change: c for n, c in counts.items()})
    observed = abs(sum(differences))
    p = sum(c for n, c in counts.items() if abs(n) >= observed) / sum(counts.values())
    return dict(problems=len(stock), repeats=repeats, stock=sum(stock), loop=sum(loop),
                better=sum(d > 0 for d in differences), worse=sum(d < 0 for d in differences),
                gain_pp=round(100 * mean(differences) / repeats, 2), p=round(p, 6))


def independent(rows):
    by_arm = {"stock_t1": {}, "looped_t3": {}}
    for r in rows:
        if r["suite"] != "livecodebench_v6_full":
            continue
        key = r["question_id"]
        arm = by_arm[r["arm"]]
        if key in arm or type(r["passed"]) is not bool or r["finish_reason"] not in ("stop", "length"):
            raise ValueError("duplicate or invalid grade")
        if r["passed"] != (r["passed_raw"] and r["finish_reason"] == "stop"):
            raise ValueError("expected stop-only scoring")
        arm[key] = r
    stock, loop = by_arm.values()
    if len(stock) != 175 or stock.keys() != loop.keys():
        raise ValueError("expected 175 matched questions")
    for key in stock:
        if any(stock[key][k] != loop[key][k] for k in ("seed", "prompt", "difficulty")):
            raise ValueError("unmatched trial")

    def scores(ids):
        return paired(*[[arm[k]["passed"] for k in ids] for arm in (stock, loop)])

    ids = sorted(stock)
    result = scores(ids)
    # Resample complete pairs to describe uncertainty across similar problems.
    delta = [loop[k]["passed"] - stock[k]["passed"] for k in ids]
    rng = Random(20)
    samples = sorted(sum(rng.choices(delta, k=len(delta))) for _ in range(20_000))
    result["bootstrap95_pp"] = [round(samples[i] * 100 / len(delta), 2) for i in (499, 19499)]
    result["difficulty"] = {d: scores([k for k in ids if stock[k]["difficulty"] == d])
                            for d in ("easy", "medium", "hard")}
    for name, arm in by_arm.items():
        result[name] = {
            "cutoffs": sum(r["finish_reason"] == "length" for r in arm.values()),
            "mean_output": round(mean(r["completion_tokens"] for r in arm.values()), 1),
            "mean_request_s": round(mean(r["req_latency_s"] for r in arm.values()), 2),
        }
    return result


def controlled(suite, size, repeats):
    """Count budgeted successes. Keep seeds of one question in one cluster."""
    arms = {}
    wall = {}
    first_ids = None
    for passes, name in enumerate(("stock_t1", "v41_t2", "v41_t3"), start=1):
        prefix = f"{AUTHOR}/{suite}_{name}"
        rows = list(records(prefix + ".jsonl"))
        rows.sort(key=lambda row: row["question_id"])
        ids = [r["question_id"] for r in rows]
        if len(rows) != size or len(set(ids)) != size or (first_ids is not None and ids != first_ids):
            raise ValueError("unmatched questions")
        first_ids = ids
        for r in rows:
            if (len(r["rep_oks"]) != repeats or any(type(b) is not bool for b in r["rep_oks"])
                    or sum(r["rep_oks"]) != r["passed_count"] or len(r["rep_think_toks"]) != repeats):
                raise ValueError("invalid repeat counts")
        with urlopen(prefix + ".summary.json", timeout=90) as stream:
            summary = json.load(stream)
        if (summary["T"] != passes or summary["effort"] != "xhigh" or summary["omega"] != 0
                or summary["think_budget"] != 28672 or summary["k_reps"] != repeats
                or summary["passed"] * repeats != sum(r["passed_count"] for r in rows)):
            raise ValueError("summary mismatch")
        arms[name] = rows
        wall[name] = summary["wall_sec"]
    stock, t2, t3 = [[r["passed_count"] for r in rows] for rows in arms.values()]
    return dict(t2=paired(stock, t2, repeats), t3=paired(stock, t3, repeats), suite_wall_s=wall,
                mean_thinking={name: round(mean(t for r in rows for t in r["rep_think_toks"]), 1)
                               for name, rows in arms.items()})


if __name__ == "__main__":
    print(json.dumps(dict(independent_lcb=independent(records(TRACES)),
                          v22_humanevalfix=controlled("humanevalfix_think", 164, 1),
                          v22_lcb=controlled("livecodebench_v6", 60, 3)), indent=2))
