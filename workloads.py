"""Per-task answers and throughput for the second round. Inputs are benchmark logs only."""
from pathlib import Path
import json
import sys

from coding_summary import BASE, EXTRA, load


def report(root):
    print("trial", "workload", "task", "tokens", "decode_tps", "first_s", "wall_s", "finish",
          "ast_matches_reference", "matches_base6_text", sep="\t")
    ref_file = root / 'base6/results.jsonl'
    reference = load(ref_file) if ref_file.exists() else {}
    for path in sorted(root.glob('*/*.jsonl')):
        if path.name not in {'edits.jsonl','concise.jsonl','results.jsonl'}:
            continue
        for task, row in load(path).items():
            if path.stem == 'results' and task not in BASE + EXTRA:
                continue
            t = row['timings']
            same = row['answer'] == reference[task]['answer'] if task in reference else '-'
            print(path.parent.name, path.stem, task, t['predicted_n'], round(t['predicted_per_second'], 2),
                  row['first_s'], row['total_s'], row['finish'], row.get('reference_ast','-'), same, sep="\t")


if __name__ == '__main__':
    report(Path(sys.argv[1]))
