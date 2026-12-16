"""Render real worker requests, holding responses privately for review before grading."""
import argparse
import json
import os
from pathlib import Path
import time

from ga1a_worker import engine, jobs, provider
from quality.grade import grade
from quality.repeat81.trial import Record
from quality.freight80.faults import Inject
from .cases import BANK


def spec(name, budget, repeat=None):
    test = dict(path="answer.py", id="function", contains="def "+name+"(")
    step = dict(id="repair", work=BANK[name][0], target=test["path"], verify=name,
                needs=[], reads=[], source_only=True, checks=[test])
    if repeat is not None:
        step["repeat_thinking"] = repeat
    return dict(goal="Implement the specified Python function, preserving the signature.",
                rules=["Output just the function. Use Python built-ins only, no imports. "
                       "Do not modify input arguments. Preserve working behaviour."],
                steps=[step], integration=[test], thinking=budget, max_tokens=2048,
                max_attempts=3, max_retries=2)


def check(name, files):
    cases = BANK[name][2]
    scores = grade(name, files["answer.py"], cases)
    for i, status in enumerate(scores):
        if status != "pass":
            detail = ("Failed example " + name + repr(tuple(cases[0][0])) +
                      " expected " + repr(cases[0][1]) + ".") if not i else "Regression check failed."
            return [dict(rule="example" if not i else "regression", detail=detail)]
    return []


def submit(folder, name, budget, repeat=None):
    folder.mkdir(mode=0o700)
    workspace = folder / "project"
    workspace.mkdir()
    (workspace/"answer.py").write_text("\n")
    queue = jobs.Queue(folder/"queue")
    key = queue.submit(workspace, spec(name, budget, repeat), allow_read=True, allow_edits=True)["id"]
    return queue, key


def inject(queue, key, text):
    engine.serve(queue, Inject(text), once=True, verifier=check)
    return engine.control(queue, key, "status")


def prepare(folder, name, budget, previous=None):
    repeat = budget if previous is not None and budget else None
    q, key = submit(folder, name, 0 if repeat else budget, repeat)
    seeds = [BANK[name][1]]
    if previous is not None:
        seeds = seeds + [previous] if repeat else [previous]
    for text in seeds:
        status = inject(q, key, text)
        if status["failed"] != {"repair": ["example"]}:
            raise ValueError("Unexpected rejection")
    with q.locked() as fd:
        job = q.load(fd, key)
        step, escalate = engine._ready(job)
        if not step or escalate != bool(repeat):
            raise ValueError("Unexpected retry policy")
        return engine._messages(job, step, q.workspace(job).read())


def generate(root, model, *, pairs=None):
    for i, name in enumerate(BANK):
        previous = None
        if pairs is not None:
            row = json.loads((pairs/"scores.json").read_text())[name]["0"]
            if not row["repeat"]:
                continue
            previous = (pairs/(name+"-0")/"proposal").read_text()
        first = None
        for budget in ((0,512) if i%2==0 else (512,0)):
            folder = root / f"{name}-{budget}"
            messages = prepare(folder, name, budget, previous)
            if first is not None and first != messages:
                raise ValueError("Unmatched messages")
            first = messages
            if model is None:
                continue
            model.calls.clear()
            start = time.monotonic()
            prompt = model.prepare(messages, max_tokens=2048, thinking=budget)
            try:
                text, _ = model.complete(prompt)
            except provider.InvalidReply:
                text = ""
            (folder/"proposal").write_text(text.rstrip("\r\n")+"\n")
            call, = model.calls
            if call["budget"] != budget or call["enabled"] != bool(budget):
                raise ValueError("Invalid budget")
            record = dict(name=name, **call, elapsed=round(time.monotonic()-start,3))
            (folder/"stats.json").write_text(json.dumps(record))
            print(json.dumps(record), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("port", type=int, help="0 for local qualification")
    parser.add_argument("--reviewed-pairs", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    root = args.directory.resolve()
    if Path.cwd().resolve() in (root, *root.parents):
        raise ValueError("Use a private folder")
    root.mkdir(mode=0o700)
    generate(root, Record(args.port) if args.port else None, pairs=args.reviewed_pairs)
