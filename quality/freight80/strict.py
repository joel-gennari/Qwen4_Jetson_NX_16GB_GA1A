"""Follow-up with one additional, pre-browser rejection of full dependency copies."""
import argparse
from pathlib import Path

from . import run, task
from .verify import verify


def distinct(key, files):
    targets = {k: path for k, path, *_ in task.STEPS}
    target = targets[key]
    for name, source in files.items():
        body = source.strip()
        if name != target and len(body) >= 128 and body in files[target]:
            return [dict(rule="copied_dependency",
                         detail=f"Your {target} contains a whole copy of {name}. "
                                f"Use {name} as reference only. Return just the separate {target} source.")]
    return verify(key, files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("port", type=int)
    parser.add_argument("--off", action="store_true")
    args = parser.parse_args()
    if args.off:
        run.plan = lambda: dict(task.plan(), thinking=0)
    run.verify = distinct
    run.run(args.directory, args.port)


if __name__ == "__main__":
    main()
