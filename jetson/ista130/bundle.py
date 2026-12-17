"""Keep one CUDA build across both arms. Vary only the draft scheduler in libllama."""
import json
from pathlib import Path
import shutil
import sys

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista125.pin import RECEIPT
from jetson.ista129 import bundle as previous
from quality.ista126.report import BUILD
from quality.ista127.report import CONTROL

PINS = {'ista124': RECEIPT, 'ista129':'21ca7adde20d93df4a525ad09b105bfd92305e77ddca6bba29909103a1d49612'}
HERE = Path(__file__).resolve().parent


def build(out, cuda):
    pin = PINS[cuda]
    previous.build(out)
    (out/'original.py').unlink()
    for name in ('activate.inc','cache.inc','link.py'):
        shutil.copyfile(HERE/name,out/name)
    run = out/'run'
    shell = replace(run.read_text(),'cd ista124/full',f'cd {cuda}/full')
    shell = replace(shell,RECEIPT,pin)
    shell = replace(shell,'cp "$d/full/qualification.txt"',f'cp {cuda}/full/qualification.txt "$out/cuda.txt"\ncp "$d/full/qualification.txt"')
    run.write_text(shell)
    trial = out/'trial.py'
    src = replace(trial.read_text(),"GPU = ROOT/'ista124/full'",f"GPU = ROOT/'{cuda}/full'")
    src = replace(src,"    if mode == 'new':\n        cuda = HERE/'full'\n",'')
    src = replace(src,"ROOT/'coding-build/shortlist/libllama.so.1'",
                  "(HERE/'full/libllama.so.1' if mode == 'new' else ROOT/'coding-build/shortlist/libllama.so.1')")
    src = replace(src,"if four != (mode=='new'):",f"if four != {cuda=='ista129'}:")
    src = replace(src,"    print(json.dumps(row), flush=True)", """    print(json.dumps(row), flush=True)
    expected = json.loads((HERE/'parity.json').read_text())[index//2][row['case']]
    if any(row[k] != v for k,v in expected.items()):
        raise ValueError('Changed timing answer')""")
    src = replace(src,"            proc.wait(25)", """            if proc.wait(25) != 0:
                raise ValueError('Failed server shutdown')""")
    src = replace(src,"if __name__ == '__main__':",r"""    counts = re.findall(r'ISTA130 totals (\d+) (\d+)',log.read_text())
    hits = sum(int(a) for a,b in counts)
    tries = sum(int(b) for a,b in counts)
    (out/f'{index}.hits').write_text(json.dumps(dict(hits=hits,tries=tries))+'\n')
    if (mode=='new' and not 0<hits<=tries) or (mode=='tuned' and counts):
        raise ValueError('Check draft scheduler dispatch')
    observed = list(map(json.loads,(out/f'{index}.thinking').read_text().splitlines()))
    expected = json.loads((HERE/'expected.json').read_text())[block*2:block*2+2]
    if len(observed)!=2 or any(any(row[k]!=v for k,v in ref.items()) for row,ref in zip(observed,expected)):
        raise ValueError('Changed specialist answer')


if __name__ == '__main__':""")
    trial.write_text(src)
    controls = []
    for i in (1,2,5):
        rows = list(map(json.loads,(BUILD/f'{i}.jsonl').read_text().splitlines()))
        keys = ('kind','route','prompt_sha256','sha256','finish','correct')
        controls.append({r['case']:{k:r[k] for k in keys} for r in rows})
    (out/'parity.json').write_text(json.dumps(controls))
    expected = list(map(json.loads,(CONTROL/'1.jsonl').read_text().splitlines()[2:]))
    keys = ('name','generated','answer_sha256','thought','proposed','accepted','finish')
    (out/'expected.json').write_text(json.dumps([{k:r[k] for k in keys} for r in expected]))
    (out/'inputs.sha256').write_text(manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__=='__main__':
    build(Path(sys.argv[1]),sys.argv[2])
