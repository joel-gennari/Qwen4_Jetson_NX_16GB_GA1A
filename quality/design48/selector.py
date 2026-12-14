"""Order-sensitive model classification diagnostic on the already-used routing bank."""
import csv
import json
from pathlib import Path
import sys
from collections import Counter

from quality.adaptive47.prepare import stage, manifest
from .bench import digest

BANK = Path(__file__).parents[1]/'routes48'
OPTIONS = {
    'C': 'review usability, layout, visual hierarchy or accessibility, feedback only',
    'F': 'build or change a visible interface, markup, styling or interaction',
    'W': 'write or revise text shown in an interface including labels, instructions and messages',
    'G': 'other work including non-UI programming, mixed tasks, unclear intent or discussion',
}


def jobs():
    items = []
    for i, line in enumerate((BANK/'holdout.txt').read_text().splitlines()):
        _, question = line.split(' ', 1)
        requests = []
        for arm, keys in [('normal','CFWG'), ('reverse','GWFC')]:
            menu = '\n'.join(f'{k} = {OPTIONS[k]}' for k in keys)
            prompt = ('Classify the requested work by main intent. Do not perform the task.\n'+menu+
                      '\nReturn only the single uppercase class letter.\nRequest: '+question)
            requests.append([arm,prompt,0])
        items.append(dict(id=i+1,requests=requests[::-1] if i%2 else requests))
    return items


def prepare(root):
    stage(root, jobs())
    (root/'client.py').write_text('''import json, sys, signal
from pathlib import Path
from short import payload, call
from transport import deadline, idle
signal.signal(signal.SIGALRM,deadline)
root=Path(sys.argv[1])
with (root/'answers.private').open('x') as out:
    for job in json.loads((root/'jobs.json').read_text()):
        for arm,text,_ in job['requests']:
            data=payload(text, False)
            data.pop('reasoning_budget_tokens')
            data.update(max_tokens=12,chat_template_kwargs={'enable_thinking':False})
            answer,row=call(data)
            print(json.dumps(answer),file=out,flush=True)
            print(json.dumps(dict(row,id=job['id'],arm=arm)),flush=True)
idle()
''')
    manifest(root)


def report(root):
    if (root/'exit').read_text().strip()!='0':
        raise ValueError('Incomplete')
    rows, outputs = [[json.loads(s) for s in (root/name).read_text().splitlines()]
                     for name in ('rows.jsonl','answers.private')]
    expected = [(j['id'],a,digest(t)) for j in jobs() for a,t,_ in j['requests']]
    if len(rows)!=len(expected) or len(outputs)!=len(rows):
        raise ValueError('Unpaired')
    labels = ''.join(s[0].replace('X','G') for s in (BANK/'holdout.txt').read_text().splitlines())
    local = json.loads((BANK/'holdout.json').read_text())['second']['predictions']
    choices = {'local':local,'normal':'','reverse':''}
    for row,answer,item in zip(rows,outputs,expected):
        if ((row['id'],row['arm'],row['prompt_sha256'])!=item or row['answer_sha256']!=digest(answer)
                or row['cache_n'] or row['thought'] or row['route']!='coding'):
            raise ValueError('Unexpected telemetry')
        valid = row['finish']=='stop' and answer.strip() in OPTIONS
        choices[row['arm']] += answer.strip() if valid else '?'
    choices['fallback'] = ''.join(a if l=='G' and a==b and a!='?' else l
                                  for l,a,b in zip(local,choices['normal'],choices['reverse']))
    results = {}
    for arm,seq in choices.items():
        results[arm] = dict(predictions=seq, correct=sum(a==b for a,b in zip(seq,labels)),
                            unnecessary=sum(a in 'CFW' and b=='G' for a,b in zip(seq,labels)),
                            invalid=seq.count('?'), correct_by_class=dict(Counter(
                                a for a,b in zip(seq,labels) if a==b)))
    flips = sum(a!=b for a,b in zip(choices['normal'], choices['reverse']))
    return dict(results=results, flips=flips, rows=rows)


if __name__ == '__main__':
    root=Path(sys.argv[2])
    if sys.argv[1]=='prepare':
        prepare(root)
    else:
        print(json.dumps(report(root),indent=2))
