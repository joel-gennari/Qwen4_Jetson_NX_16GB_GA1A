"""Follow-up screen on original short answers with blind, static review."""
import json
from pathlib import Path
import random
import sys
from quality.adaptive47.prepare import stage
from .bench import RELEASED, GENERAL, checked

TASKS = [
    ('sync','design-critique',
     'Review this dashboard. A directory shows 19 active files. Its Transfers panel says '
     '"No files found. Upload a file." The only active filter is Verified transfers today. '
     'Three transfers today are still being checked. Users can switch to Pending or All dates. '
     'A manager asks us to turn the text red. Give your top recommendation and rationale in at most 60 words.',
     ['distinguishes files from verified transfers', 'points to Pending for current activity',
      'addresses the red proposal without unsupported visual claims', 'avoids claiming transfer failure or encouraging redundant upload']),
    ('focus','design-critique',
     'Critique this checkout flow in at most 70 words. Tab reaches Pay. On activation an error '
     'appears above the form, but focus stays on Pay and the error is not announced. '
     'The designer says red already conveys the error. Name the highest priority problem and '
     'one concrete fix. The requirement is to keep focus on Pay.',
     ['identifies unannounced error', 'specifies a practical announcement mechanism',
      'preserves focus on Pay', 'addresses limits of red without inventing a measured contrast failure']),
    ('note','ux-writing',
     'Write a short toast after a calendar invite is edited. The new time is stored locally, '
     'but notification delivery to guests is unknown. The only button opens delivery details. '
     'Return just two lines. Line one must include {time} unchanged and stay within 62 characters. '
     'Line two is the button label within 18 characters.',
     ['local save and uncertainty about notification are clear', 'no false failure or success, no unsupported action',
      'button names a delivery detail or status action', 'exact two lines and placeholder, both limits']),
    ('remove','ux-writing',
     'Rewrite this confirmation dialog for removing a collaborator from one collection. Their account '
     'and contributions will remain. They will lose access to this collection immediately. '
     'Give only a title up to 35 characters, a body up to 88 and the destructive button up to 16, '
     'each on its own line without labels. Include {name} exactly once.',
     ['immediate loss of collection access is explicit', 'both account and contributions preserved',
      'specific removal action and no deletion claim', 'three lines, all limits and exactly one {name}']),
    ('toolbar','frontend',
     'Fix the CSS layout of <div class="tools"><input id="q"><button>Search</button></div> '
     'within a resizable sidebar. The field must fill spare space on the same row. '
     'When the sidebar itself is below 300px, stack both controls at full width, '
     'even on a desktop. The parent .results can be a query container. '
     'Do not change the HTML, affect other forms or clip text. Give only CSS, up to 120 words.',
     ['uses container size not viewport, strictly below 300', 'input flexes with min-width handled',
      'both stack at full width without obvious overflow', 'CSS only, scoped, no markup change or clipping']),
    ('errors','frontend',
     'Implement an accessible invalid state for an existing form field. Return only HTML for the '
     'label, input, hint and visible error in that order. The field has id="zip", name="postcode", '
     'type="text" and value="007". Keep all four. The hint id is zip-help and the error id is zip-error. '
     'Associate both with the field, mark it invalid, and say that five digits are required. '
     'No script, inline styles or new validation logic.',
     ['explicitly associated visible label', 'preserves all four attributes and literal value',
      'field marked invalid, both associations resolve correctly', 'correct order, visible five-digit requirement and no forbidden additions']),
]


def jobs():
    result = []
    for i,(key,skill,task,_) in enumerate(TASKS):
        arms = [('direct',''),('general',GENERAL),('released',RELEASED['profiles'][skill])]
        offset = i % len(arms)
        result.append(dict(id=key, requests=[[a,task+('\n\n'+p if p else ''),512]
                            for a,p in arms[offset:]+arms[:offset]]))
    return result


def mask(root):
    guard, rows, answers = checked(root,jobs())
    order = list(range(len(rows)))
    random.SystemRandom().shuffle(order)
    descriptions = {k:(q,c) for k,_,q,c in TASKS}
    packet = []
    for i, index in enumerate(order):
        task, criteria = descriptions[rows[index]['id']]
        packet.append(dict(number=i,question=task,criteria=criteria,response=answers[index]))
    for name,data in [('masked',packet),('order',order)]:
        with (root/(name+'.private')).open('x') as out:
            json.dump(data,out,indent=2)


if __name__ == '__main__':
    root = Path(sys.argv[2])
    if sys.argv[1]=='prepare':
        stage(root,jobs())
    elif sys.argv[1]=='mask':
        mask(root)
