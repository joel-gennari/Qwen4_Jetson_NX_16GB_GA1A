"""Build an isolated IQ2_XXS probe from the qualified T7 benchmark inputs."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
T7 = HERE.parent / 'round7' / 'bench'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def checked(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'Requalify {path.name}')
    return data.decode()


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Unexpected source for {old}')
    return text.replace(old, new)


def shared_dot(fast):
    """Change only the source of selectors, preserving T7 sign and scale arithmetic."""
    start = fast.index('static __device__ __forceinline__ float select_iq2_xxs(')
    dot = fast[start:fast.index('\n}', start)+2]
    dot = once(dot, 'select_iq2_xxs(', 'shared_iq2_xxs(')
    dot = once(dot, 'const int & iqs)', 'const int & iqs, const uint32_t * table)')
    dot = once(dot, 'lut_iq2_xxs[', 'table[')
    begin = dot.index('        const uint32_t bits=')
    end = dot.index('        const uint32_t perm=', begin)
    return dot[:begin] + '        const uint32_t flags=table[256+low];\n' + dot[end:] + '\n'


def build():
    repo = HERE.parents[1] / 'llama.cpp'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    fast = checked(T7/'fast.cuh', '39b3cdf1fedf1c18b4cafedd3e9a6960596022d280c8bf0f4204903c0d82c277')
    up = checked(T7/'up.cuh', '0b9b23bdac835c0b1e041523d3b0cb4d8a177c2f6fb5c1ac2222ce4fca615177')
    probe = checked(T7/'probe.cu', '5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    args = shlex.split((T7/'command').read_text())
    if args[-3:] != ['probe.cu', '-o', 'probe'] or not any('sm_87' in f for f in args):
        raise ValueError('Recheck T7 flags')
    out = HERE / 'bench'
    out.mkdir()
    prefix = probe[:probe.index('template<ggml_type type, class X, bool up>')]
    (out/'fast.cuh').write_text(fast)
    (out/'up.cuh').write_text(up)
    (out/'probe.cu').write_text(prefix + shared_dot(fast) + (HERE/'fused.cuh').read_text()
                                + (HERE/'probe.inc').read_text())
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args, cwd=out, check=True, env=env)
    print('Ready')


if __name__ == '__main__':
    build()
