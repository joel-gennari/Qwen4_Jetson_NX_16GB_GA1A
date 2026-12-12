"""Tabulate local copies of the fixed Qwen4 trials. No model or network needed."""
import json
import re
import shlex
import sys
from pathlib import Path
from statistics import median


def method(run):
    args = shlex.split((run / "command").read_text())
    modes = []
    if "GGML_CUDA_GRAPH_CHUNK_SIZE=0" in args:
        modes.append("whole")
    if "-t" in args:
        modes.append("threads" + args[args.index("-t") + 1])
    if "GGML_CUDA_GRAPH_OPT=1" in args:
        modes.append("graph")
    if "--backend-sampling" in args:
        modes.append("backend")
    if "--spec-draft-p-min" in args:
        modes.append("p" + args[args.index("--spec-draft-p-min") + 1])
    if "--spec-type" in args:
        source = "mixed" if "QWEN4_MIXED=1" in args else "stock"
        precision = "q8" if "Q8_0" in args[args.index("-md") + 1] else "q4"
        name = source + "-" + precision + "-df" + args[args.index("--spec-draft-n-max") + 1]
    else:
        depth = args[args.index("./serve") + 2]
        name = "plain" if depth == "0" else "mtp" + depth
    return "-".join([name] + modes)


def summary(run):
    if not (run/"exit").exists():
        return "in progress"
    if (run/"exit").read_text().strip() != "0":
        return "failed"
    rows = [json.loads(s) for s in (run/"results.jsonl").read_text().splitlines()]
    long = [r for r in rows if r["case"] in ("code", "prose")]
    checks = [r["correct"] for r in rows if r["correct"] is not None]
    def rates(kind=None):
        return median(r["timings"]["predicted_per_second"] for r in long
                      if kind is None or r["case"] == kind)
    def peak(regex):
        found = [float(n) for n in re.findall(regex, (run/"telemetry").read_text())]
        return max(found, default=0)
    load = int((run/"ready").read_text()) - int((run/"started").read_text())
    fields = [f"{sum(checks)}/{len(checks)}", f"{rates():.2f}", f"{rates('prose'):.2f}",
              f"{rates('code'):.2f}", f"{median(r['first_s'] for r in long):.3f}",
              str(load), str(int(peak(r'RAM (\d+)/'))), str(int(peak(r'SWAP (\d+)/'))),
              str(peak(r'gpu@([\d.]+)C')), str(int(peak(r'VDD_IN (\d+)mW'))),
              str(sum(r["finish"] != "stop" for r in rows))]
    return "\t".join(fields)


if __name__ == "__main__":
    print("trial\tmethod\tchecks\tmedian_tps\tprose_tps\tcode_tps\tfirst_s\tload_s\tpeak_RAM_MB\tpeak_swap_MB\tpeak_GPU_C\tpeak_mW\tnonstop")
    for path in sorted(Path(sys.argv[1]).glob("*/command")):
        print(path.parent.name, method(path.parent), summary(path.parent), sep="\t")
