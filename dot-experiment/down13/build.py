"""Reuse down12's fixtures, arithmetic and verified T7 command for a fresh device probe."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
PREV = HERE.parent / 'down12'
T7 = HERE.parent / 'round7/bench'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def checked(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Requalify '+path.name)
    return raw.decode()


def source():
    old = checked(PREV/'probe.inc', '5e27786cb08a6206b9864a51eb3d362eedb9b51b0f0448796d542458df9991d2')
    fixture = old[:old.index('        attributes(0,')]
    fixture += (HERE/'fixture.inc').read_text().split('// Launch')[0]
    fixture += old[old.index('        std::vector<X> vx'):old.index('    void launch(')]
    fixture += (HERE/'fixture.inc').read_text().split('// Launch')[1] + '\n'
    parity = old[old.index('    void parity()'):old.index('    void time_dense()')]
    parity = parity.replace('void parity()', 'void parity(int multiplier)')
    parity = parity.replace('(i*13)%32', '(i*multiplier)%32')
    parity = parity.replace('m < 4;', 'm < modes;').replace('size*6', 'size*2*(modes-1)')
    return fixture + parity + (HERE/'timing.inc').read_text()


def kernel(fast):
    # Use exactly the prior eight-warp mode as a second control.
    prior = checked(PREV/'down.cuh', 'aabac5ed13b4b4b6e4f736f2296fe36e04eb343a1866a0212c16518f5b954d47')
    # Recover the unmodified T7 arithmetic and stride logic.
    anchor = fast.index('template<ggml_type type, bool lookup>\n__launch_bounds__')
    base = fast[anchor:fast.index('\n}', anchor)+2]
    base = base.replace('template<ggml_type type, bool lookup>', 'template<ggml_type type, int group, bool interleave>')
    base = base.replace('MMVQ_MAX_BATCH_SIZE*32', '(interleave ? 4 : 1)*group*32')
    base = base.replace('t7_down(', 'tile_down(').replace('<lookup>', '<false>')
    start = base.index('    const uint32_t row =')
    end = base.index('    const uint32_t route =', start)
    base = base[:start]+'''    const uint32_t row = 2*(group*blockIdx.x + threadIdx.y) + side;
    const uint32_t token = interleave ? threadIdx.z : blockIdx.z;
    if constexpr (1024 % group != 0) {
        if (row >= 2048) return;
    }
'''+base[end:]
    if 'lookup' in base or 'tile_down(' not in base or '4 : 1)*group' not in base:
        raise ValueError('Unexpected T7 down implementation')
    # The original mode 1 depends on prior selectors in discarded compile-time branches.
    prior_builder = PREV/'build.py'
    checked(prior_builder, '8df0c39bc37c3265e25c8e6b0ef58aee0f9e094d5650482a8e28fac89b70be54')
    import runpy
    dot = runpy.run_path(str(prior_builder))['shared_dot']
    return dot(fast,'iq2_xs') + dot(fast,'iq2_s') + prior + '\n' + base + '\n'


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
    program = prefix + kernel(fast) + source()
    out = HERE/'bench'
    out.mkdir()
    (out/'fast.cuh').write_text(fast)
    (out/'up.cuh').write_text(up)
    (out/'probe.cu').write_text(program)
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args, cwd=out, check=True, env=env)
    print('Ready')


if __name__ == '__main__':
    build()
