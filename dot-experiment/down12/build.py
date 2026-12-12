"""Generate a standalone IQ2 down probe from verified T7 inputs."""
import hashlib
import os
from pathlib import Path
import re
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
T7 = HERE.parent / 'round7' / 'bench'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def checked(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f'Requalify {path.name}')
    return raw.decode()


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Unexpected source for {old}')
    return text.replace(old, new)


def shared_dot(fast, kind):
    """Read sign selectors from shared memory, optionally stage magnitudes too."""
    signs = {'iq2_xs': 128, 'iq2_s': 256}[kind]
    prefix = 'static __device__ __forceinline__ float '
    name = 'select_' + kind
    start = fast.index(prefix + name + '(')
    dot = fast[start:fast.index('\n}', start)+2]
    dot = once(dot, name+'(', 'staged_'+kind+'(')
    dot, count = re.subn(r'\biqs\s*\)', 'iqs, const uint32_t * table)', dot, count=1)
    if count != 1:
        raise ValueError('Unexpected dot signature')
    mag = 'lut_' + kind + '['
    a = dot.index(mag)
    b = dot.index('];', a)
    index = dot[a+len(mag):b]
    dot = once(dot, dot[a:b+1], f'all_tables ? table[{signs} + ({index})] : {mag}{index}]')
    a = dot.index('        const uint32_t bits=')
    b = dot.index('        const uint32_t perm=', a)
    dot = dot[:a] + '        const uint32_t flags=table[low];\n' + dot[b:]
    if 'lookup' in dot:
        raise ValueError('Unexpected sign decoder')
    return 'template<bool all_tables>\n' + dot + '\n'


def kernel(fast):
    return (shared_dot(fast, 'iq2_xs') + shared_dot(fast, 'iq2_s')
            + (HERE / 'down.cuh').read_text())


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
    prefix = probe[:probe.index('template<ggml_type type, class X, bool up>')]
    source = prefix + kernel(fast) + (HERE / 'probe.inc').read_text()
    out = HERE / 'bench'
    out.mkdir()
    (out/'fast.cuh').write_text(fast)
    (out/'up.cuh').write_text(up)
    (out/'probe.cu').write_text(source)
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args, cwd=out, check=True, env=env)
    print('Ready')


if __name__ == '__main__':
    build()
