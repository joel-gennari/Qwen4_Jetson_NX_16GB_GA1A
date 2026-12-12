"""Verify the selected two-file repairs and caller after a temporary file round trip."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from quality.round19 import files, reason_trial as short, evaluate as e, prepare as p, report


def check(label,root):
    if label == 'short_dev':
        from quality.round19.feedback_extra import EXTRA
    else:
        from quality.round19.reasoning_extra import EXTRA
    folder = p.ROOT/label
    result = short.summary(label)
    first = p.read(folder/'first.jsonl')
    changes = files.reread(folder,'next',root/f'lab-19-{label}-next')
    final = {r['name']:r for r in p.read(folder/'combined.jsonl')}
    records = []
    with TemporaryDirectory() as tmp:
        for (task,_,text), row in zip(short.originals(label,root),first):
            name = task[0]
            if not report.solved(final.get(name,row)):
                continue
            modules = task[2:4]
            src = e.definitions(text,modules)
            for r,reply in changes:
                if r['name']==name:
                    i = r['part']
                    src[i], = e.definitions(reply,[modules[i]])
            src = files.materialize(task,src,Path(tmp)/name)
            parts = [e.test(fn[0],code,fn[4]+fn[5]) for fn,code in zip(modules,src)]
            parts.append(e.pipeline(task,src))
            if not all(x['status']=='pass' for x in parts):
                raise ValueError('Round trip changed results')
            caller = (*task[4][:2], EXTRA[name], [])
            records.append(dict(name=name,recovered=name in result['gains'],
                                cases=sum(len(x['checks']) for x in parts),
                                extra=e.pipeline((*task[:4],caller),src)['checks']))
    if len(records)!=result['correction']['solves']:
        raise ValueError('Missing credited project')
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label',choices=['short_dev','reasoning'])
    parser.add_argument('--reviewed-root',type=Path,required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.label,args.reviewed_root),indent=2))
