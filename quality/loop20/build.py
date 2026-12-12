"""Build a private libllama using the pinned Ninja flags. Run on the Jetson."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

PATCH = 'd325ae4274bb436b5e4901daf6321ee9147fc4073e61c325768dd56664bbf1ef'
ADAPTER = 'a9388bb7be806a0546b0605c7af93645a4a04b32b22c8593b1c96d9e37136dd0'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def main():
    root = Path.cwd()
    source = root / 'llama.cpp'
    out = Path(sys.argv[1]).resolve()
    for name, digest in [('loop.patch', PATCH), ('adapter.gguf', ADAPTER)]:
        if sha256((out/name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    if (subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source).decode().strip() != PIN
            or subprocess.check_output(['git', 'status', '--porcelain', '--', 'src'], cwd=source)):
        raise ValueError('Expected clean pinned source')
    shutil.copytree(source/'src', out/'src')
    # The older scheduler has the same copy callback but lacks the Inkling exception.
    # Use its existing shard and metadata switches, leaving the CLI intact.
    subprocess.run(['git', 'apply', '--exclude=common/arg.cpp', '--exclude=src/llama-context.cpp',
                    'loop.patch'], cwd=out, check=True)
    context = out/'src/llama-context.cpp'
    mark = '    // the slot maps of the MoE cache'
    text = context.read_text()
    if text.count(mark) != 1:
        raise ValueError('Unexpected scheduler')
    context.write_text(text.replace(mark, '    if (lctx->model.shares_layer_weights()) { return false; }\n\n'+mark))
    os.chdir(source/'build')
    commands = subprocess.check_output(['ninja', '-t', 'commands', 'llama'], text=True).splitlines()
    link, = [c for c in commands if ' -shared ' in c and ' -o bin/libllama.so.' in c]
    args = shlex.split(link.removeprefix(': && ').removesuffix(' && :'))
    args[args.index('-o')+1] = str(out/'libllama.so.1')
    jobs = []
    for i, obj in enumerate(args):
        if not obj.startswith('src/CMakeFiles/llama.dir/') or not obj.endswith('.o'):
            continue
        line, = [c for c in commands if ' -o '+obj+' -c ' in c]
        flags = shlex.split(line)
        unit = Path(flags[-1])
        if unit.suffix == '.cxx':
            copy = out/unit.name
            copy.write_text(unit.read_text().replace(str(source/'src'), str(out/'src')))
        else:
            copy = out/unit.relative_to(source)
        args[i] = str(out/Path(obj).name)
        jobs.append(flags[:1]+['-I'+str(out/'src')]+flags[1:flags.index('-MD')]+['-c', str(copy), '-o', args[i]])
    if not jobs:
        raise ValueError('No objects')
    jobs.sort(key=lambda job: 'qwen4exp.cpp' not in Path(job[-3]).read_text())
    with ThreadPoolExecutor(4) as pool:
        for result in pool.map(subprocess.call, jobs):
            if result:
                raise RuntimeError('Compile failed')
    subprocess.run(args, check=True)
    print(sha256((out/'libllama.so.1').read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
