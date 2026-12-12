"""Generate two variants from the pinned CUDA kernel in a private build directory."""
import hashlib
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def generate(source):
    if hashlib.sha256(source).hexdigest() != '404d03a49c34af034a6a6090a7aacc65c6d7e8ccb37539ce29d1ad429ad5de5b':
        raise ValueError('Unexpected GDN source')
    base = source.decode().split('template <bool KDA, bool keep_rs_t, bool replay = false>')[0]
    kernel = base[base.index('template <int S_v, bool KDA'):]
    if kernel.count('blockIdx.x') != 1 or kernel.count('blockIdx.z') != 2 or kernel.count('* 4, 2)') != 1:
        raise ValueError('Unexpected indexing')
    tiled = kernel.replace('gated_delta_net_cuda(', 'by_head(')
    tiled = tiled.replace('blockIdx.x', 'tile_head').replace('blockIdx.z', 'blockIdx.x').replace('tile_head', 'blockIdx.z')
    capped = kernel.replace('gated_delta_net_cuda(', 'five_blocks(').replace('* 4, 2)', '* 4, 5)')
    return base + tiled + capped


def build():
    repo = ROOT/'llama.cpp'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    flags = shlex.split((ROOT/'dot-experiment/round7/bench/command').read_text())
    if flags[-3:] != ['probe.cu', '-o', 'probe'] or not any('sm_87' in f for f in flags):
        raise ValueError('Recheck compiler flags')
    code = generate((repo/'ggml/src/ggml-cuda/gated_delta_net.cu').read_bytes())
    out = HERE/'bench'
    out.mkdir()
    (out/'probe.cu').write_text(code + (HERE/'probe.inc').read_text())
    # init_fastdiv_values uses the pinned ggml assertion handler.
    libs = repo/'build/bin'
    flags.extend(['-L'+str(libs), '-lggml-base', '-Xlinker', '-rpath', '-Xlinker', str(libs)])
    subprocess.run(flags, cwd=out, check=True)
    print('Ready')


if __name__ == '__main__':
    build()
