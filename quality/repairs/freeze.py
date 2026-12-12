"""Run only the reviewed, locally authored fixtures before inference. No answer input."""
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from tasks import TASKS, SLOT
from fixtures import CASES


def program(lang):
    if lang == 'cpp':
        yield '#include <iostream>\n#include <vector>\n#include <cstdint>\nusing namespace std;'
    elif lang == 'py':
        yield 'import json'
    for name, task in TASKS.items():
        if not name.startswith(lang + '_'):
            continue
        template = task.split('```')[1].split('\n', 1)[1]
        assert len(SLOT.findall(template)) == 3
        for indices in product(range(3), repeat=3):
            it = iter(indices)
            source = SLOT.sub(lambda m: m[1].split('§')[next(it)], template)
            calls = ','.join(call for call,_ in CASES[name])
            if lang == 'py':
                yield source + f'print(json.dumps([{calls}]))'
            elif lang == 'js':
                yield '{\n' + source + f'console.log(JSON.stringify([{calls}]));\n}}'
            else:
                tag = name + ''.join(map(str, indices))
                outputs = ' << "," << '.join(call for call,_ in CASES[name])
                yield f'namespace {tag} {{\n{source}int run() {{cout << "[" << {outputs} << "]\\n"; return 0;}} }}'
                yield f'int run_{tag}={tag}::run();'
    if lang == 'cpp':
        yield 'int main(){}'


def freeze():
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for lang, run in [('py',[sys.executable,'-ISB']), ('js',['node']), ('cpp',[])]:
            path = Path(tmp) / ('cases.' + lang)
            path.write_text('\n'.join(program(lang)))
            if lang == 'cpp':
                exe = str(path.with_suffix(''))
                subprocess.run(['c++','-std=c++17',str(path),'-o',exe],check=True)
                run = [exe]
            else:
                run.append(str(path))
            lines = iter(subprocess.check_output(run,text=True,timeout=15).splitlines())
            for name in TASKS:
                if not name.startswith(lang + '_'):
                    continue
                variants = result[name] = {}
                for patch in product('ABC',repeat=3):
                    got = json.loads(next(lines))
                    variants[''.join(patch)] = [i for i,(v,(_,want)) in
                        enumerate(zip(got,CASES[name],strict=True),1) if json.dumps(v)!=json.dumps(want)]
                winners = [key for key,misses in variants.items() if not misses]
                if len(winners)!=1:
                    raise ValueError((name,winners))
            assert next(lines,None) is None
    return result


if __name__ == '__main__':
    print(json.dumps(freeze(),sort_keys=True))
