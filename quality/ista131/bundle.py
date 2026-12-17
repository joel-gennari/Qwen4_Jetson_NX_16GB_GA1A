"""Only export frozen requests and the two instrumented library pins."""
from pathlib import Path
import json
import shutil
import sys

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista125.pin import RECEIPT
from jetson.ista130.bundle import PINS
from jetson.ista130.pin import ENGINE
from quality.ista110.bundle import verified, schedule
from quality.ista127 import bundle as previous

STAGES = [(111,'confirm'),(112,'challenge'),(114,'branch')]


def tasks():
    return [j for _,stage in STAGES for j in schedule(*verified(stage)) if j['arm']=='guided512']


def build(out):
    previous.build(out)
    (out/'tasks.json').write_text(json.dumps(tasks()))
    shutil.copyfile(Path(__file__).with_name('bands.py'),out/'phases.py')
    client = out/'client.py'
    client.write_text(replace(client.read_text(),'from phases import split','from phases import bands as split'))
    run = out/'run'
    s = replace(run.read_text(),'cd ista124/full','cd ista129/full')
    s = replace(s,RECEIPT,PINS['ista129'])
    s = replace(s,'control_check() {',f'''control_check() {{
    (cd ista130/full && echo "{ENGINE}  qualification.txt" | sha256sum --quiet -c - && sha256sum --quiet -c qualification.txt)''')
    run.write_text(s)
    trial = out/'trial.py'
    s = replace(trial.read_text(),"ROOT/'ista124/full'","ROOT/'ista129/full'")
    s = replace(s,'coding-build/shortlist/libllama.so.1','ista130/full/libllama.so.1')
    s = replace(s,'        dispatch = sorted',"""        if 'GA1A_GROUP84 rows=4' not in log.read_text():
            raise ValueError('Missing four-row marker')
        dispatch = sorted""")
    s = replace(s,'            proc.wait(25)',"""            if proc.wait(25)!=0:
                raise ValueError('Failed shutdown')""")
    trial.write_text(replace(s,"if __name__ == '__main__':", r"""    counts = re.findall(r'ISTA130 totals (\d+) (\d+)',log.read_text())
    hits = sum(int(a) for a,b in counts)
    tries = sum(int(b) for a,b in counts)
    if not 0<hits<=tries:
        raise ValueError('Missing scheduler reuse')
    (out/f'{index}.hits').write_text(json.dumps(dict(hits=hits,tries=tries,rows=4))+'\n')


if __name__ == '__main__':"""))
    (out/'inputs.sha256').write_text(manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__=='__main__':
    build(Path(sys.argv[1]))
