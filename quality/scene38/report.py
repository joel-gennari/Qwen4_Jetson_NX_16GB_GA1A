"""Validate inert scene data without executing any generated code."""
import json
import math
from pathlib import Path
import re
import sys

from quality.scene38.client import digest, FRAME, TASK

OUT = Path('results/2026-12-13/lab-38')
CHILD = set('head hair leftEye rightEye mouth sweater shorts leftArm rightArm leftHand rightHand leftLeg rightLeg leftShoe rightShoe'.split())
KITE = {'kite','tail','string','handle'}
LIGHT = {'handle','cap','bulb'}
STAGES = ('base','kite','light','restart','restart','light','light','restart','whole')
NEED = dict(base=CHILD, kite=KITE, light=LIGHT, restart=CHILD|LIGHT, whole=CHILD|KITE)


def parse(answer, stage):
    parts = json.loads(answer)
    if not isinstance(parts,list) or not 1 <= len(parts) <= 100:
        raise ValueError('parts')
    index = {}
    for p in parts:
        if not isinstance(p,list) or len(p)!=10:
            raise ValueError('row')
        name, shape, color, *numbers = p
        if (not isinstance(name,str) or not re.fullmatch('[a-zA-Z0-9_-]{1,64}',name) or name in index or
                shape not in ('sphere','box','cylinder') or not isinstance(color,str) or
                not re.fullmatch('#[a-fA-F0-9]{6}',color)):
            raise ValueError('labels')
        if (not all(type(n) in (float,int) and math.isfinite(n) for n in numbers)
                or not all(-4<=n<=6 for n in numbers[:3]) or not all(0<n<4 for n in numbers[3:6])
                or abs(numbers[6])>360):
            raise ValueError('dimensions')
        index[name] = numbers[:3]
    if not NEED[stage].issubset(index):
        raise ValueError('missing')
    if stage in ('base','restart','light') and any(re.search('kite|tail|string', n, re.I) for n in index):
        raise ValueError('stale')
    if stage=='base' and (LIGHT|KITE).intersection(index):
        raise ValueError('attached')
    if stage=='light' and len(index)!=3:
        raise ValueError('extra')
    for n, pos in [('handle',[0.95,1.75,0]), ('rightHand',[0.95,1.75,0]), ('bulb',[0.95,2.08,0])]:
        if n in index and index[n]!=pos:
            raise ValueError('anchor')
    return parts


def normalized(answer, stage):
    """Secondary only. Restore delimiters, never infer coordinates or names."""
    try:
        return parse(answer,stage)
    except json.JSONDecodeError:
        if '{"name":' in answer:
            answer = answer.replace('{"name":','[').replace('"shape":','').replace('}',']')
            return parse(answer,stage)
        return parse('['+answer+']',stage)


def collect(root):
    from quality.clarify31.report import guard
    data = dict(guard=guard(root))
    rows = [json.loads(l) for l in (root/'rows.jsonl').read_text().splitlines()]
    for row, line in zip(rows, (root/'scene.private').read_text().splitlines(), strict=True):
        answer = json.loads(line)
        if row['answer_sha256']!=digest(answer):
            raise ValueError('Changed scene')
        try:
            parts = parse(answer,row['stage'])
        except ValueError as error:
            row['schema'] = 'json' if isinstance(error,json.JSONDecodeError) else str(error)
            try:
                repaired = normalized(answer,row['stage'])
            except ValueError:
                pass
            else:
                row.update(syntax_repair='row delimiters' if '{"name":' in answer else 'outer brackets',
                           parts=len(repaired))
        else:
            row.update(schema='pass',parts=len(parts))
    data['rows'] = rows
    return data


def summary(data):
    rows = data['rows']
    if tuple(r['stage'] for r in rows)!=STAGES or rows[2]['start_s']<180:
        raise ValueError('Unexpected order or early correction')
    for r in rows:
        if r['cache_n'] or not r['thought'] or r['prompt_sha256']!=digest(FRAME+'\n'+TASK[r['stage']]):
            raise ValueError('Unmatched')
    result = {}
    for name in TASK:
        group = [r for r in rows if r['stage']==name]
        result[name] = dict(calls=len(group), passed=sum(r['schema']=='pass' and r['finish']=='stop' for r in group),
                            unique_answers=len({r['answer_sha256'] for r in group}),
                            mean_s=round(sum(r['wall_s'] for r in group)/len(group),4),
                            tokens=sum(r['predicted_n'] for r in group))
    result['split_s']=round(rows[1]['start_s']+rows[1]['wall_s'],4)
    result['first_delivery_s']=round(rows[2]['start_s']+rows[2]['wall_s'],4)
    return result


if __name__ == '__main__':
    data = collect(Path(sys.argv[1])) if len(sys.argv)==2 else json.loads((OUT/'run.json').read_text())
    report = summary(data)
    print(json.dumps(data if len(sys.argv)==2 else report,indent=2))
