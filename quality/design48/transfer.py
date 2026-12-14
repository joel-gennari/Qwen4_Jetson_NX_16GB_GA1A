"""Fresh paired validation and separate development replay of the extra checks."""
import json
from pathlib import Path
import random
import sys
from . import open_tasks, validation
from .candidate import revised, RELEASED
from .bench import checked, stage


def jobs(dev):
    tasks = open_tasks.TASKS if dev else validation.TASKS
    result=[]
    for i,(key,skill,task,_) in enumerate(tasks):
        arms = [('revised',revised(skill))]
        if not dev:
            arms.append(('released',RELEASED['profiles'][skill]))
        if i%2:
            arms.reverse()
        result.append(dict(id=key, requests=[[a,task+'\n\n'+p,512] for a,p in arms]))
    return result


def run(op,root,dev):
    work=jobs(dev)
    if op=='prepare':
        return stage(root,work)
    guard,rows,answers=checked(root,work)
    tasks=open_tasks.TASKS if dev else validation.TASKS
    lookup={k:(s,t,c) for k,s,t,c in tasks}
    if op=='mask':
        order=list(range(len(rows)))
        random.SystemRandom().shuffle(order)
        packet=[]
        for i,j in enumerate(order):
            _, question, criteria=lookup[rows[j]['id']]
            packet.append(dict(number=i,question=question,criteria=criteria,response=answers[j]))
        for name,data in [('masked',packet),('order',order)]:
            with (root/(name+'.private')).open('x') as out:
                json.dump(data,out,indent=2)
        return
    order,packet,review=[json.loads((root/(n+'.private')).read_text()) for n in ('order','masked','review')]
    if sorted(order)!=list(range(len(rows))) or sorted(r['number'] for r in review)!=sorted(order):
        raise ValueError('Check blinded review')
    for r in review:
        i=r['number']
        j=order[i]
        skill,question,criteria=lookup[rows[j]['id']]
        bits=r['bits']
        if (len(bits)!=4 or set(bits)-set('10') or packet[i]!=dict(number=i,question=question,
                                                                criteria=criteria,response=answers[j])):
            raise ValueError('Unexpected response or grade')
        rows[j].update(skill=skill,bits=bits,passed=bits=='1111' and rows[j]['finish']=='stop')
    print(json.dumps(dict(rows=rows,guard=guard),indent=2))


if __name__ == '__main__':
    run(sys.argv[1],Path(sys.argv[2]),sys.argv[3]=='dev')
