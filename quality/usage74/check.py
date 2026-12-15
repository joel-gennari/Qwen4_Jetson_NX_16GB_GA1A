"""Measure line coverage and local preview costs on fresh disposable repositories."""
from collections import Counter
import gc
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile
import time
import tracemalloc
from unittest.mock import patch

from index.usage import find_usage
from quality.usage74.cases import grade, projects


def compare():
    directory = Path(__file__).parent
    for line in (directory / 'frozen.sha256').read_text().splitlines():
        digest, path = line.split()
        if sha256(Path(path).read_bytes()).hexdigest() != digest:
            raise ValueError('Fixture or scoring drift')
    summary = {label: Counter() for label in ('named', 'aliases', 'prose')}
    times = [[], []]
    peaks = [[], []]
    with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, HOME=temp, GIT_CONFIG_NOSYSTEM='1'):
        for i, (group, files, query, owner, caller) in enumerate(projects()):
            root = Path(temp).resolve() / str(i)
            subprocess.run(['git', 'init', '-q', root], check=True)
            for path, body in files.items():
                (root/path).parent.mkdir(parents=True, exist_ok=True)
                (root/path).write_text(body)
            subprocess.run(['git', '-C', root, 'add', '.'], check=True)
            scores = {}
            for mode in (i % 2, 1 - i % 2):
                gc.collect()
                tracemalloc.start()
                try:
                    start = time.perf_counter()
                    result = find_usage(root, query, list(files), trace=bool(mode))
                    times[mode].append((time.perf_counter() - start)*1000)
                    peaks[mode].append(tracemalloc.get_traced_memory()[1])
                finally:
                    tracemalloc.stop()
                scores[mode] = grade(result, owner, caller)
            row = summary[group]
            row.update(tasks=1, control_pairs=int(scores[0][1]), trace_pairs=int(scores[1][1]),
                       false_links=scores[1][2], lost_definitions=int(scores[0][0] and not scores[1][0]),
                       lost_pairs=int(scores[0][1] and not scores[1][1]))
    return dict(results=summary, median_ms=[round(median(t), 2) for t in times],
                max_python_bytes=[max(p) for p in peaks])


if __name__ == '__main__':
    print(json.dumps(compare(), indent=2))
