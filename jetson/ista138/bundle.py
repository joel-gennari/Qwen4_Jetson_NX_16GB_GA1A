"""Freeze the two workstation workflows on the nine used Round 137 projects."""
import json
from pathlib import Path
import re
import shutil
import sys

from ga1a_os import harness, ista_harness, ista_session, project
from jetson.ista132 import probe
from jetson.ista136.bundle import fixture
from jetson.ista137.bundle import bank, digest, parts_for
from quality.ista110.report import require

# Each label is a separate, reversible session. Put the three challenge cases first.
STAGES = {name + str(limit): (name, limit) for name in ('qwen4', 'ista')
          for limit in (512, 1024, 2048, 4096)}


EXTENSION = {name+'4096more': (name, 4096) for name in ('qwen4', 'ista')}


def single(ws, job, target):
    a, b = job['targets']
    require(target in (a, b), 'Unknown target')
    match = re.fullmatch(r'Fix (\S+) and (\S+) together\. Repair (\w+) and (\w+) only\. (.*)',
                         job['prompt'], re.S)
    require(match and match.groups()[:2] == (a, b), 'Unexpected task')
    _, _, first, second, rest = match.groups()
    function, other = (first, b) if target == a else (second, a)
    task = (f'Fix {target} only. Repair {function} only. Review {other}. '
            'The other module will be fixed separately to the same specification. ' + rest)
    prefix, question = harness.split(task)
    parts = project.gather(ws, ws.files(), question)
    require(project.wants_edit(question) and len(question.encode()) <= 4096
            and [p.file.name for p in parts] == [target, other, *job['context']]
            and all(p.text == p.file.text for p in parts[:2]), 'Unexpected Qwen4 inputs')
    return parts, harness.guidance(prefix, question) + project.prompt_for(question, parts, [], True)


def requests(label):
    model, budget = (STAGES | EXTENSION)[label]
    jobs = bank('first' if label in EXTENSION else 'challenge')
    if budget in (512, 2048):
        jobs += bank('first')
    for job in jobs:
        with fixture(job) as ws:
            for target in (('both',) if model == 'ista' else job['targets']):
                if model == 'ista':
                    parts = parts_for(ws, job)
                    prompt = ista_harness.pair_prompt(parts, job['prompt'], [])
                else:
                    parts, prompt = single(ws, job, target)
                yield dict(name=job['name'], target=target, model=model, budget=budget,
                           partial=sum(p.text != p.file.text for p in parts),
                           penalty=0.0 if model == 'ista' else 1.5, limit=5120,
                           prompt=prompt, prompt_sha256=digest(prompt))


RETRY = 'retry4096'


def corrections(source, label='ista2048'):
    """Use the original visible verifier output and reviewed replies only."""
    from jetson.ista138.report import measured
    rows, _ = measured(source, label)
    grades = json.loads((source/(label+'-grades.json')).read_text())
    failures = json.loads((source/'failures.private').read_text())
    require(set(failures) == {g['name'] for g in grades if needs_retry(g)}, 'Unexpected feedback')
    jobs = {j['name']:j for j in bank('first') + bank('challenge')}
    for row, grade in zip(rows, grades, strict=True):
        name = row['name']
        require(grade['name'] == name and grade['answers'] == [row['sha256']], 'Different prior')
        if not needs_retry(grade):
            require(name not in failures and not grade['issue_sha256'], 'Ineligible correction')
            continue
        job = jobs[name]
        feedback = failures[name]
        prior = (source/f"{row['index']:02}.private").read_text()
        require(digest(prior) == row['sha256'] and digest(feedback) == grade['issue_sha256'],
                'Changed failure evidence')
        regenerate = grade['delivery'] != 'applied'
        with fixture(job) as ws:
            parts = parts_for(ws, job)
            prompt = ista_harness.correction_prompt(parts, job['prompt'], [],
                                                    '' if regenerate else prior, feedback)
        yield dict(name=name, target='both', model='ista', budget=4096, partial=0, penalty=0.0,
                   limit=5120, prompt=prompt, prompt_sha256=digest(prompt), prior_sha256=digest(prior),
                   feedback_sha256=digest(feedback), regenerate=regenerate)


def needs_retry(grade):
    check = grade['visible']
    return grade['delivery'] != 'applied' or check['passed'] != check['total']


def build(out, label, source=None):
    rows = list(corrections(source) if label == RETRY else requests(label))
    require(rows, 'No eligible requests')
    out.mkdir(mode=0o700)
    for path, name in [(ista_session.__file__, 'peer.py'), (probe.__file__, 'probe.py'),
                         (Path(__file__).parents[1]/'ista133/trial.py', 'trial.py'),
                         (Path(__file__).with_name('study.py'), 'runner.py')]:
        shutil.copyfile(path, out/name)
    (out/'requests.json').write_text(json.dumps(rows))
    if label == RETRY:
        manifest = [{k:v for k,v in j.items() if k != 'prompt'} for j in rows]
        (out/'retry-inputs.json').write_text(json.dumps(manifest, indent=2)+'\n')
    (out/'run').write_text('''#!/bin/bash
set -eu
umask 077
dir=$(cd "$(dirname "$0")" && pwd)
trap 'echo "$?" > "$dir/exit"' EXIT
cd "$HOME/.local/share/ga1a-os/current"
python3 -EsBu -c '
import sys
from pathlib import Path
sys.path.append(sys.argv[1])
from runner import main
main(Path(sys.argv[1]), sys.argv[2])' "$dir" ''' + label + '\n')


if __name__ == '__main__':
    build(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]) if len(sys.argv) > 3 else None)
