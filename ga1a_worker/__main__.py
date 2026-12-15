"""Local controls for an independent GA1A worker."""
import argparse
import json
import os
from pathlib import Path
import sys

from . import engine, jobs, provider


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--state", type=Path, default=Path.home()/".local/share/qwen4/worker")
    subs = parser.add_subparsers(dest="command", required=True)
    submit = subs.add_parser("submit", allow_abbrev=False, help="Read a plan from standard input")
    submit.add_argument("--workspace", type=Path, required=True)
    submit.add_argument("--allow-read", action="store_true", required=True,
                        help="Allow the listed files and task to be read and sent to the local model")
    submit.add_argument("--allow-edits", action="store_true",
                        help="Approve scoped edits and rollback of failed changes for this job")
    run = subs.add_parser("serve", allow_abbrev=False, help="Run an independent consumer")
    run.add_argument("--port", type=int, default=8094)
    run.add_argument("--ruff", type=Path, help="Absolute path to trusted Ruff 0.14.10 for ruff_names steps")
    run.add_argument("--poll", type=float, default=1.0)
    mode = run.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true")
    mode.add_argument("--drain", action="store_true")
    for command in ("status", "pause", "resume", "cancel", "approve", "diff"):
        sub = subs.add_parser(command, allow_abbrev=False)
        sub.add_argument("id")
        if command == "approve":
            sub.add_argument("digest")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        queue = jobs.Queue(args.state)
        if args.command == "serve":
            engine.serve(queue, provider.LocalModel(args.port), once=args.once, drain=args.drain,
                         poll=args.poll, ruff=args.ruff)
            return
        if args.command == "submit":
            plan = jobs.parse(sys.stdin.buffer.read(2 * 1024 * 1024 + 1))
            result = queue.submit(args.workspace, plan, allow_read=args.allow_read,
                                  allow_edits=args.allow_edits)
        else:
            result = engine.control(queue, args.id, args.command, getattr(args, "digest", None))
        print(json.dumps(result))
    except (ValueError, OSError, TypeError, KeyError, RecursionError, OverflowError):
        parser.exit(1, "Request refused. Check input, permissions, workspace, worker lease and job status.\n")
    except KeyboardInterrupt:
        parser.exit(130)


if __name__ == "__main__":
    main()
