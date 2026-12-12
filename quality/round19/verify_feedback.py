"""Recheck first and recovered project solves using temporary modules and fresh caller cases."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from quality.round19 import feedback_trial as f, files, report, evaluate as e, prepare as p
from quality.round19.feedback_extra import EXTRA


def check(label, root):
    folder = p.ROOT/label
    summary = f.summary(label)
    jobs, _ = f.plan(label,root,folder)
    attempts = p.read(folder/'next.jsonl')
    e.verify(jobs,attempts)
    replies = p.read(root/f'lab-19-{label}-next'/'answers.private')
    if len(replies)!=len(attempts) or any(e.digest(a)!=r['answer_sha256'] for r,a in zip(attempts,replies)):
        raise ValueError('Mismatched retries')
    first = p.read(folder/'first.jsonl')
    final = {r['name']:r for r in p.read(folder/'combined.jsonl')}
    results = []
    with TemporaryDirectory() as tmp:
        for (task,_,text), row in zip(f.original(label,root),first):
            name = task[0]
            if not report.solved(final.get(name,row)):
                continue
            modules = task[2:4]
            src = e.definitions(text,modules)
            for r,a in zip(attempts,replies):
                if r['name']==name:
                    i = r['part']
                    src[i], = e.definitions(a,[modules[i]])
            src = files.materialize(task,src,Path(tmp)/name)
            outcomes = [e.test(fn[0],s,fn[4]+fn[5]) for fn,s in zip(modules,src)]
            outcomes.append(e.pipeline(task,src))
            if not all(x['status']=='pass' for x in outcomes):
                raise ValueError('File round trip changed score')
            extra = EXTRA.get(name, [])
            checks = e.pipeline((*task[:4],(*task[4][:2],extra,[])),src)['checks'] if extra else []
            results.append(dict(name=name, cases=sum(len(r['checks']) for r in outcomes),
                                recovered=name in summary['gains'], extra=checks))
    if len(results)!=summary['correction']['solves']:
        raise ValueError('Missing credited projects')
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label', choices=['feedback_dev','feedback'])
    parser.add_argument('--reviewed-root',type=Path,required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.label,args.reviewed_root),indent=2))
