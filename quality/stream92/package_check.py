"""Private 1.11 gateway with a temporary owner root and existing idle model."""

from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
import tempfile


@contextmanager
def temporary_gateway():
    if not Path.cwd().name.startswith('stream92-'):
        raise ValueError('Need a separate private trial directory')
    archive = Path('ga1a-1.11.0.pyz').resolve(strict=True)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / 'test'
        state = Path(temp) / 'state'
        for action in ('install', 'verify'):
            subprocess.run(
                [sys.executable, '-IB', str(archive), action, '--root', str(root)],
                check=True,
                stdout=subprocess.DEVNULL,
            )
        sys.path.insert(0, str(root / 'current'))
        from ga1a_os import headless

        if not Path(headless.__file__).resolve().is_relative_to(root / 'releases/1.11.0'):
            raise ValueError('Wrong gateway')
        headless.private(state)
        pid = int(Path('../logs/server.pid').read_text())
        with headless.gateway(8094, state, pid, False):
            yield headless.session(state)


def main():
    import bench

    with temporary_gateway() as info:
        with open('rows.jsonl', 'x') as out:
            tasks = [('css', 'AB'), ('functions', 'BA')]
            if sys.argv[1:] == ['--middle']:
                tasks = tasks[1:]
            for name, order in tasks:
                for arm in order:
                    row = bench.run(info, name, arm)
                    print(name, arm, row['ok'], row['wall_ms'], flush=True)
                    print(json.dumps(row), file=out, flush=True)


if __name__ == '__main__':
    main()
