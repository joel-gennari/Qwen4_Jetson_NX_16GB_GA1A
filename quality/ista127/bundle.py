"""One monitored R124 process, identical specialist text with Off and 512."""
import json
from pathlib import Path
import sys

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from quality.ista110.bundle import verified, schedule
from quality.ista126 import bundle as prior


def tasks():
    cases,_ = verified('branch')
    return schedule(cases, ('guided0','guided512'))


def build(out):
    prior.build(out)
    (out/'tasks.json').write_text(json.dumps(tasks()))
    client = out/'client.py'
    source = replace(client.read_text(),'    body = request(job)',
                     "    body = dict(request(job),timings_per_token=True)")
    source = replace(source, "    thought = False", """    thought = False
    marks = []""")
    source = replace(source, 'return text.strip(),thought,timings,finish',
                     'return text.strip(),thought,timings,finish,marks')
    source = replace(source, "            text += delta", """            reasoning = bool(delta.get('reasoning_content') or delta.get('reasoning'))
            visible = bool(delta.get('content'))
            if event.get('timings') and 'draft_n' in timings:
                phase = 'mixed' if reasoning and visible else 'reason' if reasoning else 'answer' if visible else 'other'
                marks.append((timings['draft_n'],timings['draft_n_accepted'],phase))
            text += delta""")
    source = replace(source,'answer,thought,t,finish = parse(response)',
                     'answer,thought,t,finish,marks = parse(response)')
    source = replace(source,"        del row['value']", """        from phases import split
        row['phases'] = split(marks,t['draft_n'],t['draft_n_accepted'])
        del row['value']""")
    client.write_text(source)
    (out/'phases.py').write_bytes(Path(__file__).with_name('phases.py').read_bytes())
    (out/'inputs.sha256').write_text(manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__=='__main__':
    build(Path(sys.argv[1]))
