"""Probe and privately link five-position kernels on the pinned SM87 installation."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import sys

from score import score, qualified

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'round11/t11'
T7 = HERE.parent / 'round7/bench'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def checked(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'Requalify {path.name}')
    return data.decode()


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Review source for {old}')
    return text.replace(old, new)


def headers(base, old):
    packed = checked(base/'packed.cuh', '65401f0a02ce955cd1662464f3aa22217703383f2bcc58c5fab943e1b13fdcbe')
    up = checked(old/'up.cuh', '0b9b23bdac835c0b1e041523d3b0cb4d8a177c2f6fb5c1ac2222ce4fca615177')
    prefix = checked(old/'probe.cu', '5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    # Fallback is mode zero, expand_iq2_xxs with the SM87 limit for IQ2_XXS.
    up = once(up, '__launch_bounds__(4*', '__launch_bounds__(MMVQ_MAX_BATCH_SIZE*')
    prefix = once(prefix.split('template<ggml_type type, class X, bool up>')[0], 'tokens = 4', 'tokens = 5')
    down = packed[packed.index('template<ggml_type type, bool lookup>\n__launch_bounds__'):]
    down = once(down[:down.index('\n}')+2], 'void t7_down(', 'void t7_down_five(')
    fused = packed[packed.index('template<bool local_tables>\n__launch_bounds__'):]
    fused = once(fused, '__launch_bounds__(128, 1)', '__launch_bounds__(160, 1)')
    fused = once(fused, 'void fused2048(', 'void fused2048_five(')
    return {'fast.cuh': packed+'\n'+down+'\n'+fused, 'up.cuh': up,
            'probe.cu': prefix+(HERE/'probe.inc').read_text()}


def dispatch(src, selected):
    # Keep the original specializations and fallbacks for every other shape.
    types = {'xs': 'GGML_TYPE_IQ2_XS', 's': 'GGML_TYPE_IQ2_S'}
    conditions = ['type == '+value for key, value in types.items() if key in selected]
    if conditions:
        start = src.index('                if (ncols_dst >= 2 && ncols_dst <= 4)')
        block = src[start:src.index('\n                }', start)+18]
        extra = once(block, 'ncols_dst >= 2 && ncols_dst <= 4',
                     'ncols_dst == 5 && ('+' || '.join(conditions)+')')
        extra = once(extra, 't7_down<type, false>', 't7_down_five<type, false>')
        src = once(src, block, block+'\n'+extra)
    if 'gate' in selected:
        start = src.index('        if (fusion.gate && !fusion.shared_up && !fusion.x_bias')
        block = src[start:src.index('\n        }', start)+10]
        extra = once(block, 'ncols_dst >= 2 && ncols_dst <= 4', 'ncols_dst == 5')
        extra = once(extra, 'fused2048<true>', 'fused2048_five<true>')
        src = once(src, block, block+'\n'+extra)
    return src


def commands(text, base, out):
    cc, ld = map(shlex.split, text.splitlines())
    if (cc[-4:] != ['-c', 'mmvq.cu', '-o', 'mmvq.o'] or not any('sm_87' in f for f in cc)
            or ld[ld.index('-o')+1] != str(base/'candidate.so')):
        raise ValueError('Unexpected link inputs')
    cc[cc.index('-I'+str(base))] = '-I'+str(out)
    ld[ld.index(str(base/'mmvq.o'))] = str(out/'mmvq.o')
    ld[ld.index('-o')+1] = str(out/'candidate.so')
    return cc, ld


def compile_local(out, cmds):
    (out/'commands.txt').write_text(''.join(shlex.join(cmd)+'\n' for cmd in cmds))
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    for cmd in cmds:
        subprocess.run(cmd, cwd=out, check=True, env=env)


def build(log=None):
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    checked(repo/'ggml/src/ggml-cuda/mmvq.cuh','b37f8359f519ba90ddecd9cb3ca5f8c2ae05685bfae6813d435d75763c2bb006')
    src = checked(BASE/'mmvq.cu', 'e9ad7ecaf7a16baad56a0386180f0a6943d2d3f3aab8a761afae3ca55aca4fec')
    files = headers(BASE,T7)
    bench = HERE/'bench'
    if log is None:
        args = shlex.split((T7/'command').read_text())
        if args[-3:] != ['probe.cu','-o','probe'] or not any('sm_87' in f for f in args):
            raise ValueError('Unexpected probe command')
        bench.mkdir()
        for name, content in files.items():
            (bench/name).write_text(content)
        compile_local(bench, [args])
        print('Ready')
        return

    selected = qualified(score(log.read_text()))
    if not selected or any((bench/name).read_text() != text for name, text in files.items()):
        raise ValueError('No eligible paths or changed probe')
    out = HERE/'five'
    cmds = commands((BASE/'commands.txt').read_text(), BASE, out)
    out.mkdir()
    (out/'packed.cuh').write_text(files['fast.cuh'])
    (out/'mmvq.cu').write_text(dispatch(src, selected))
    print('Enabled at five positions:', ', '.join(selected), flush=True)
    compile_local(out,cmds)
    receipt = ''.join(hashlib.sha256((out/name).read_bytes()).hexdigest()+'  '+name+'\n'
                      for name in ('packed.cuh','mmvq.cu','candidate.so'))
    (out/'qualification.txt').write_text(receipt)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(receipt, end='')


if __name__ == '__main__':
    if len(sys.argv) > 2:
        raise SystemExit('Usage: build.py [probe.txt]')
    build(Path(sys.argv[1]) if len(sys.argv) == 2 else None)
