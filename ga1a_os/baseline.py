"""Reconstruct the saved boost72 timing budget without contacting the board."""
import json
from math import isfinite
from pathlib import Path
from statistics import median

from jetson.stock73.bundle import blocks
from jetson.stock73.report import rates, validate


RESULTS = Path(__file__).resolve().parents[1] / 'results/2026-12-16'
DEPTH = 4


def checked_pair(row, earlier, task, block):
    """Round 73 omitted accepted counts. Only borrow them for identical outputs."""
    validate(row, task, 'boost', block)
    t = earlier['timings']
    if (row['name'] != earlier['case'] or row['answer_sha256'] != earlier['sha256']
            or row['finish'] != 'stop' or earlier['finish'] != 'stop'
            or earlier['route'] != 'coding' or earlier['different'] or t['cache_n']):
        raise ValueError('Unmatched coding replay')
    for key in ('prompt_n', 'predicted_n', 'draft_n'):
        if type(row[key]) is not int or row[key] <= 0 or row[key] != t[key]:
            raise ValueError(f'Invalid or mismatched {key}')
    if (not isfinite(row['wall_s']) or not 0 < row['first_s'] <= row['wall_s']
            or not 0 < row['prompt_ms'] <= row['wall_s'] * 1000 - row['predicted_ms']):
        raise ValueError('Invalid request timing')
    count, remainder = divmod(row['draft_n'], DEPTH)
    accepted = t['draft_n_accepted']
    if (remainder or type(accepted) is not int or not 0 <= accepted <= row['draft_n']
            or row['predicted_n'] != 1 + count + accepted):
        raise ValueError('Inconsistent four-proposal pass')
    return accepted


def report(root=RESULTS):
    rows = []
    accepted = 0
    for block, (arm, jobs) in enumerate(zip((1, 2, 5), blocks(), strict=True)):
        tasks = [task for task in jobs if task[3] == 'long']
        names = {task[0] for task in tasks}
        current = root / 'lab-73' / f'boost{block}.jsonl'
        previous = root / 'lab-72/comparison' / f'{arm}.jsonl'
        batch = [r for r in map(json.loads, current.read_text().splitlines()) if r['kind'] == 'long']
        prior = [r for r in map(json.loads, previous.read_text().splitlines()) if r['case'] in names]
        if len(names) != 2 or len(prior) != 2 or {r['case'] for r in prior} != names:
            raise ValueError('Incomplete or duplicate reference pair')
        by_name = {r['case']: r for r in prior}
        for task, row in zip(tasks, batch, strict=True):
            accepted += checked_pair(row, by_name[task[0]], task, block)
            rows.append(row)

    proposed = sum(r['draft_n'] for r in rows)
    passes = proposed // DEPTH
    ms = sum(r['predicted_ms'] for r in rows)
    prompts = sum(r['prompt_ms'] for r in rows)
    measured = rates(rows)
    measured.update(requests=len(rows), prompt_tokens=sum(r['prompt_n'] for r in rows),
                    prompt_ms=round(prompts, 3), generation_ms=round(ms, 3),
                    median_first_s=round(median(r['first_s'] for r in rows), 5), proposals=proposed)
    return dict(profile='boost72', round73=measured,
                round72_matched=dict(accepted=accepted),
                derived=dict(acceptance_pct=round(100 * accepted / proposed, 3),
                             passes=passes, ms_per_pass=round(ms / passes, 3),
                             tokens_per_pass=round(measured['tokens'] / passes, 3),
                             ms_per_token=round(ms / measured['tokens'], 3),
                             residual_ms=round(measured['request_s'] * 1000 - ms - prompts, 3)))


if __name__ == '__main__':
    print(json.dumps(report(), indent=2, allow_nan=False))
