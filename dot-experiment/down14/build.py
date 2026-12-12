"""Generate synthetic down-projection tests against the exact five12 kernel."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess

HERE = Path(__file__).resolve().parent
T7 = HERE.parent/'round7/bench'
FIVE = HERE.parent/'five12/five'
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def checked(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Requalify '+path.name)
    return raw.decode()


def spread(bits):
    # Each product spreads four alternating source bits. Carries never reach
    # any of the four selected output positions. Check every mask below.
    return ((bits & 85)*0x104104 & 0x04040404) | ((bits & 170)*0x820820 & 0x40404040)


def dot(src, kind):
    start = src.index('static __device__ __forceinline__ float select_'+kind+'(')
    fn = src[start:src.index('\n}', start)+2]
    fn = fn.replace('float select_', 'float2 paired_')
    fn = fn.replace('const int & iqs)', 'const int & iqs, const block_q8_1 * second)')
    fn = fn.replace('    int sumi0 = 0;', '    int other0 = 0, other1 = 0;\n    int sumi0 = 0;')
    a = fn.index('        const uint32_t flags=')
    b = fn.index('        const uint32_t perm=',a)
    fn = fn[:a]+'''        const uint32_t flags=(((bits&85u)*0x104104u)&0x04040404u)
                            | (((bits&170u)*0x820820u)&0x40404040u);
'''+fn[b:]
    a = fn.index('        const int u0 =')
    b = fn.index('\n    }',a)
    c = fn.index('    const int sumi =',b)
    d = fn.index('    return d * sumi;',c)
    other = fn[a:b].replace('sumi','other').replace('bq8_1','second')
    other = other.replace('u0','other_u0').replace('u1','other_u1')
    finish = fn[c:d].replace('sumi','other').replace('bq8_1','second')
    finish = finish.replace('float d =','float other_d =')
    fn = fn[:b]+'\n        if constexpr (pair) {\n'+other+'\n        }'+fn[b:d]+'''
    float extra = 0.f;
    if constexpr (pair) {
'''+finish+'''        extra = other_d * other;
    }
    return make_float2(d*sumi, extra);
}
'''
    return 'template<bool pair>\n'+fn


def source(fast, original):
    for bits in range(256):
        if spread(bits) != sum(((bits>>k)&1) << (4*k+2) for k in range(8)):
            raise ValueError('Invalid sign spread')
    prefix = original[:original.index('template<ggml_type type, class X, bool up>')]
    prefix = prefix.replace('tokens = 4', 'tokens = 5').replace('#include "up.cuh"', '')
    return (prefix + dot(fast,'iq2_xs') + dot(fast,'iq2_s')
            + (HERE/'pair.cuh').read_text() + (HERE/'probe.inc').read_text())


def build():
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != PIN:
        raise ValueError('Requalify upstream')
    fast = checked(FIVE/'packed.cuh','17336c8eabe04dacac3b09c1ece0386a21d46abdc104dcd5787a53b1450e644f')
    original = checked(T7/'probe.cu','5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    args = shlex.split((T7/'command').read_text())
    if args[-3:] != ['probe.cu','-o','probe'] or not any('sm_87' in f for f in args):
        raise ValueError('Unexpected SM87 probe command')
    out = HERE/'bench'
    out.mkdir()
    (out/'fast.cuh').write_text(fast)
    (out/'probe.cu').write_text(source(fast,original))
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args,cwd=out,env=env,check=True)
    print('Ready')


if __name__ == '__main__':
    build()
