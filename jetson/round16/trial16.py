"""Compare the actual T7 control with the corrected four-proposal build."""
import ast
import hashlib
import inspect
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.extend(str(ROOT/p) for p in ('jetson/round11','jetson/round12','jetson','quality/round16'))
import compare
sys.path.insert(0, str(compare.ROOT))
from pairs import ORDER, diagnostic, extra
from cases import TASKS

LIBS = {'A':'round7/t7','B':'group15/full'}
DEPTH = {'A':3,'B':4}
SIGNATURES = {'quota':('allowed','events','limit','window'),
              'calendar':('free_slots','busy','start','end','minimum'),
              'runsort':('merge_unique','streams')}


def signature(name, text):
    match = re.fullmatch(r'\s*```(?:python|py)?\s*\n(.*?)```\s*',text,re.S)
    if not match:
        return False
    try:
        tree = ast.parse(match[1].strip())
    except (ValueError, SyntaxError):
        return False
    func, *params = SIGNATURES[name]
    defs = [d for d in tree.body if isinstance(d, ast.FunctionDef) and d.name == func]
    if len(defs) != 1:
        return False
    args = defs[0].args
    return (not args.vararg and not args.kwarg and not args.kwonlyargs and
            [a.arg for a in args.posonlyargs+args.args] == params)


def requests(index, screen, confirm=False):
    if screen:
        yield list(extra('calendar'))[1]
        yield list(extra('quota'))[0]
        return
    _, (original,newer) = ORDER[index]
    yield from compare.suite([original])
    yield from extra(newer)
    if original == 'tiles':
        if confirm:
            from holdout import HOLDOUT
        for task in TASKS + (HOLDOUT if confirm else ()):
            yield task,None


def run(out, index):
    from bench import generate
    from coding import syntax
    from edits import match_code
    screen = (out/'mode').read_text().strip() == 'screen'
    arm = ORDER[index][0]
    confirm = (out/'holdout.sha256').exists()
    quality = {t[0] for t in TASKS}
    if confirm:
        from holdout import HOLDOUT
        quality.update(t[0] for t in HOLDOUT)

    def measure(log, _):
        if screen:
            probe = HERE.parent / 'contracts16' / 'probe.py'
            with (out/'template-check.txt').open('x') as f:
                subprocess.run([sys.executable,'-B',str(probe),'18094'],stdout=f,check=True)
        for task, expected in requests(index, screen, confirm):
            start = log.stat().st_size
            row = generate(18094,task,0)
            with log.open('rb') as f:
                f.seek(start)
                routes = [s.split(b'qwen4_route=')[1].split()[0].decode()
                          for s in f if b'qwen4_route=' in s]
            route = 'edits' if expected else 'coding'
            if routes != [route] or row['timings']['cache_n'] or row['finish'] not in ('stop','length'):
                raise ValueError('Unexpected route, cache or stop on '+task[0])
            name, text = task[0], row.pop('answer')
            row.update(arm=arm,depth=DEPTH[arm],gpu=LIBS[arm],route=route,
                       sha256=hashlib.sha256(text.encode()).hexdigest())
            if name in quality:
                # Review these separately on the Mac. Never collect other timing outputs for execution.
                with (out/f'{arm}.quality').open('a') as f:
                    print(json.dumps(dict(case=name,answer=text,finish=row['finish'])),file=f)
            else:
                if expected:
                    row['reference_ast'] = match_code(text,expected)
                elif task[3] is None:
                    row['syntax'] = syntax(text)
                else:
                    try:
                        val = json.loads(text)
                        row['correct'] = (val == task[3] and all(type(x) is int for x in val))
                    except ValueError:
                        row['correct'] = False
                if name in SIGNATURES:
                    row['signature'] = signature(name,text)
                    # Inspect the generated library and tests as text only, outside Git.
                    (out/f'{arm}.{name}.txt').write_text(text)
                row['diagnostic'] = diagnostic(row,text)
            print(json.dumps(row),flush=True)
    compare.trial(out,index,schedule=ORDER,libraries=LIBS,measure=measure,
                  depth=DEPTH[arm],template=HERE/'contract.jinja' if arm=='B' else None)


if __name__ == '__main__':
    if 'template' not in inspect.signature(compare.trial).parameters or not (HERE/'contract.jinja').is_file():
        raise RuntimeError('Require current compare.py and generated template')
    if sys.argv[1:] == ['--preflight']:
        for arm in LIBS:
            names = [task[0] for i,(a,_) in enumerate(ORDER) if a==arm for task,_ in requests(i,False)]
            if len(set(names)) != 25 or len(names)!=25:
                raise RuntimeError('Unexpected suite')
    else:
        run(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
