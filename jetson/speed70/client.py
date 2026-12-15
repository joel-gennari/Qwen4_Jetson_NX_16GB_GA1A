"""Measure the coding requests. Only aggregate counters and answer hashes leave memory."""
import hashlib
import json
from pathlib import Path


def measure(port, log, tasks):
    from bench import generate
    for expected in tasks:
        pos = log.stat().st_size
        row = generate(port, expected['task'], 0)
        digest = hashlib.sha256(row.pop('answer').encode()).hexdigest()
        with log.open('rb') as f:
            f.seek(pos)
            routes = [l.split(b'qwen4_route=')[1].split()[0] for l in f if b'qwen4_route=' in l]
        if routes != [b'coding'] or row['timings']['cache_n'] != 0:
            raise ValueError('Unexpected route or cache reuse')
        row.update(sha256=digest, route='coding')
        row['different'] = [k for k, v in expected.items()
                            if k != 'task' and row.get(k, row['timings'].get(k)) != v]
        print(json.dumps(row), flush=True)


if __name__ == '__main__':
    measure(8094, Path(Path('logs/latest').read_text().strip()),
            json.loads(Path(__file__).with_name('tasks.json').read_text()))
