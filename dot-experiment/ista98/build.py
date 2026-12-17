"""Build a standalone IQ3_S probe against the native multi-token MoE kernel."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def checked(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError('Unexpected ' + path.name)
    return data.decode()


def source(cuda, bench, fixture):
    checked(cuda/'vecdotq.cuh', '5e6882fe30b86f2f1ba294542ec88866c962e8f90500d4e035882eff3942f975')
    checked(cuda.parent/'ggml-common.h', '0061131b615c5721fc88a78feeb22c1f8c450f1c2646a317d80796a653bf595c')
    mm = checked(cuda/'mmvq.cu', '9b0d80e59135698e2e95163e833e305a8cd8ed410f0d9c4e4be996ba784cf986')
    orig = checked(bench/'probe.cu', '5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    # Exclude host dispatch (would require linking the server libraries).
    device = mm[:mm.index('// Host function:')] + mm[mm.index('template <ggml_type type>\nstatic constexpr __device__ int get_mmvq_mmid_max_batch_for_device'):mm.index('template<ggml_type type>\nstatic std::pair<dim3, dim3> calc_launch_params')]
    prefix = orig[orig.index('#include "fast.cuh"'):orig.index('template<ggml_type type, class X, bool up>')]
    return device + prefix.replace('tokens = 4', 'tokens = 5').replace('up.cuh', 'tile.cuh') + fixture


def build():
    repo = ROOT/'llama.cpp'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream')
    bench = ROOT/'dot-experiment/round7/bench'
    out = HERE/'bench'
    out.mkdir()
    packed = checked(ROOT/'dot-experiment/group15/full/packed.cuh',
                     '5040bac6b16407b4b2647d80552bc70a94889f5eace66a97ff090635245e3e38')
    (out/'fast.cuh').write_text(packed)
    (out/'tile.cuh').write_bytes((HERE/'tile.cuh').read_bytes())
    (out/'probe.cu').write_text(source(repo/'ggml/src/ggml-cuda', bench, (HERE/'fixture.inc').read_text()))
    args = shlex.split(checked(bench/'command', '2047d541ce496fe43263038d791cdfdf90374cc5d6638905df1600cb9ebeaa19'))
    if args[-3:] != ['probe.cu','-o','probe'] or not any('sm_87' in arg for arg in args):
        raise ValueError('Unexpected SM87 command')
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args[:-3]+['-Xptxas=-v']+args[-3:], cwd=out, check=True, env=env)


if __name__ == '__main__':
    build()
