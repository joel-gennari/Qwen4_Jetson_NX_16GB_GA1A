"""Derive isolated T6 projection experiment from pinned T5 and original parity tests."""
from pathlib import Path
import hashlib
import os
import re
import shlex
import subprocess
import sys

root = Path(__file__).resolve().parent
iq = root.parent/'iq2'
t4 = iq/'t4'
t5 = root.parent/'next/t5'
repo = root.parent.parent/'llama.cpp'
src = repo/'ggml/src/ggml-cuda'
bench = root/'bench'
pin = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'
types = ['iq2_xxs','iq2_xs','iq2_s']

def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(2**20),b""):
            h.update(chunk)
    return h.hexdigest()

def once(s, anchor, new):
    if s.count(anchor)!=1: raise ValueError(anchor)
    return s.replace(anchor,new)

def expand(t):
    orig=(src/'vecdotq.cuh').read_text()
    symbol='vec_dot_'+t+'_q8_1'
    a=orig.index("static __device__ __forceinline__ float "+symbol+"(")
    fn=orig[a:orig.index('\n}',a)+2].replace(symbol,"expand_"+t)
    a=fn.index('        const int signs0 =') if t=='iq2_s' else fn.index('        const uint32_t signs = unpack_ksigns')
    b=fn.index('        const int u1 =',a)
    signs='signs_packed_8[l0/2]' if t=='iq2_s' else 'q2[l0/2] >> 9'
    if t=='iq2_xs':
        signs=f'({signs}) | ((__popc({signs}) & 1u) << 7)'
    body=f'        const uint32_t signs = {signs};\n'
    for n in (0,1):
        mag=f'uint32_t(grid_pos[{n}])' if t=='iq2_s' else 'grid_pos.'+'xy'[n]
        body+=f'        const uint32_t add{n} = (((signs >> {4*n}) & 15u) * 0x204081u) & 0x01010101u;\n'
        body+=f'        const int grid_{"lh"[n]} = int(({mag} ^ (255u * add{n})) + add{n});\n'
    body+='        const int u0 = get_int_b4(bq8_1[iqs/2].qs, l0 + 0);\n'
    return fn[:a]+body+fn[b:]+'\n'

def generate(selected):
    packed=(t4/'packed.cuh').read_text()
    kernel=packed[packed.index('template<ggml_type type>\n__launch_bounds__'):packed.index('static __device__ __forceinline__ float expand_iq2_xxs')]
    kernel=once(kernel,'void iq2_down(','void t6_down(')
    for t in selected:
        kernel=once(kernel, 'vec_dot_iq2_s_q8_1' if t=='iq2_s' else 'packed_'+t, 'expand_'+t)
    return packed+'\n'+expand('iq2_xs')+expand('iq2_s')+kernel

def compile_probe():
    bench.mkdir()
    (bench/'fast.cuh').write_text(generate(types))
    text=(iq/'parity.cu').read_text().replace('#include "packed.cuh"','#include "fast.cuh"')
    text=text.replace('iq2_down<type>', 't6_down<type>')
    a=text.index('        mul_mat_vec_q_moe<type, 2, gate')
    b=text.index('    };',a)
    text=text[:a]+'''        iq2_down<type><<<grid, threads>>>(x, y, ids, a, cols/QK_K, nc*cols/QK8_1, routes*rows,
                                            rows*cols/QK_K, cols/QK8_1, rows, routes);
'''+text[b:]
    text=text.replace('packed_iq2_xxs : packed_iq2_xs','expand_iq2_xxs : expand_iq2_xs')
    text=text.replace('T3 down-only IQ2 half-warp kernel with upstream IQ2_S dot','T5 vs T6 arithmetic signs, padded outputs vs upstream')
    text=text.replace('upstream %.3f, packed %.3f','T5 %.3f, T6 %.3f').replace('Paired upstream/packed','Paired T5/T6')
    (bench/'probe.cu').write_text(text)
    args=shlex.split((t4/'commands.txt').read_text().splitlines()[-1])
    args[-3:]=['probe.cu','-o','probe']
    (bench/'command').write_text(shlex.join(args)+'\n')
    subprocess.run(args,cwd=bench,check=True)
    (bench/'header.sha256').write_text(sha(bench/'fast.cuh')+'\n')
    print('ready')

if __name__=='__main__':
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==pin
    assert re.search(r'MemAvailable:\s+(\d+)',Path('/proc/meminfo').read_text())[1]
    assert int(re.search(r'MemAvailable:\s+(\d+)',Path('/proc/meminfo').read_text())[1]) > 2050*1024
    if sys.argv[1]=='compile':
        os.environ.update(TMPDIR=str(bench),CUDA_CACHE_PATH=str(bench/'cache'))
        compile_probe()
