"""Generate a standalone IQ1_M comparison from pinned Orin CUDA sources."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fused13.build import FIVE, PIN, T7, checked, once

# Low-to-high bytes in the two source registers for __byte_perm.
BANKS = (0x000901f9, 0x0007fff7)


def selector(entry):
    # GPU grid alternates low/high nibbles. PRMT wants each half consecutive.
    digits = [(entry >> (8*(i%4) + 4*(i//4))) & 15 for i in range(8)]
    if max(digits) > 2:
        raise ValueError('Non-ternary IQ1_M grid')
    word = sum(x << (4*i) for i, x in enumerate(digits))
    for shifted in (0,1):
        perm = word | (shifted*0x44444444)
        for i,x in enumerate(digits):
            j = (perm >> (4*i)) & 15
            byte = (BANKS[j//4] >> (8*(j%4))) & 255
            if byte != (8*x - 7 - 2*shifted) & 255:
                raise ValueError('Unexpected signed coefficient')
    return word


def table(header):
    if '#define IQ1M_DELTA 0.125f' not in header:
        raise ValueError('Unexpected IQ1_M shift')
    body = header.split('GGML_TABLE_BEGIN(uint32_t, iq1s_grid_gpu, NGRID_IQ1S)')[1].split('GGML_TABLE_END()')[0]
    values = [selector(int(v,16)) for v in re.findall('0x[0-9a-fA-F]+', body)]
    if len(values) != 2048:
        raise ValueError('Unexpected IQ1_M grid size')
    return ('static const __device__ uint32_t iq1_selectors[2048] = {\n'
            + ','.join(f'0x{v:08x}u' for v in values) + '};\n')


def dot(source):
    a = source.index('static __device__ __forceinline__ float vec_dot_iq1_m_q8_1(')
    fn = source[a:source.index('\n}',a)+2]
    fn = once(fn,'vec_dot_iq1_m_q8_1(', 'selector_iq1_m(')
    fn = once(fn,'const int & iqs)', 'const int & iqs, const uint32_t * table)')
    a = fn.index('    float sumf[2]')
    b = fn.index('    const uint16_t * sc = ',a)
    body = '''#pragma unroll
    for (int j=0; j<4; ++j) {
        const unsigned qh = bq1->qh[2*iqs+j/2] >> (4*(j%2));
        const uint32_t flags = ((qh >> 3) & 1u) * 0x44444444u;
        const uint32_t perm = table[qs[j] | ((qh & 7u) << 8)] | flags;
        const int lo = __byte_perm(BANK0, BANK1, perm);
        const int hi = __byte_perm(BANK0, BANK1, perm >> 16);
        sumi[j/2] = ggml_cuda_dp4a(lo, get_int_b4(bq8_1[iqs].qs, 2*j), sumi[j/2]);
        sumi[j/2] = ggml_cuda_dp4a(hi, get_int_b4(bq8_1[iqs].qs, 2*j+1), sumi[j/2]);
    }
'''
    for i,word in enumerate(BANKS):
        body = body.replace('BANK'+str(i),f'0x{word:08x}u')
    return once(fn[:a]+body+fn[b:],
                'return d * ((sumi[0] + sumf[0]) * sc0 + (sumi[1] + sumf[1]) * sc1);',
                'return (d * 0.125f) * (sumi[0]*sc0 + sumi[1]*sc1);')+'\n'


def reference(src):
    # Same generic fusion and loop as five12. Resolve compile-time traits for IQ1_M.
    a = src.index('template <', src.index('// Dedicated MoE multi-token kernel.'))
    fn = src[a:src.index('\n}',a)+2]
    fn = once(fn,'get_mmvq_mmid_max_batch_for_device<type>()','MMVQ_MAX_BATCH_SIZE')
    fn = once(fn,'get_vdr_mmvq(type)','VDR_IQ1_M_Q8_1_MMVQ')
    a = fn.index('    constexpr vec_dot_q_cuda_t vec_dot_q_cuda')
    b = fn.index('    const bool shared_expert',a)
    return fn[:a]+'    constexpr auto vec_dot_q_cuda = vec_dot_iq1_m_q8_1;\n'+fn[b:]+'\n'


def program(root):
    header = checked(root/'ggml-common.h','0061131b615c5721fc88a78feeb22c1f8c450f1c2646a317d80796a653bf595c')
    vec = checked(root/'ggml-cuda/vecdotq.cuh','5e6882fe30b86f2f1ba294542ec88866c962e8f90500d4e035882eff3942f975')
    return table(header)+dot(vec)+(HERE/'iq1.cuh').read_text()


def build():
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip() != PIN:
        raise ValueError('Requalify upstream')
    src = checked(FIVE/'mmvq.cu','cc96990979cb68fb9471162b0ccbc8a189647bdca27666e77e9335ebc5a0389c')
    original = checked(T7/'probe.cu','5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    prefix = once(original[:original.index('template<ggml_type type, class X, bool up>')], 'tokens = 4', 'tokens = 5')
    args = shlex.split((T7/'command').read_text())
    if args[-3:] != ['probe.cu','-o','probe'] or not any('sm_87' in f for f in args):
        raise ValueError('Unexpected SM87 probe command')
    fast = program(repo/'ggml/src')
    out = HERE/'bench'
    out.mkdir()
    (out/'fast.cuh').write_text(fast)
    (out/'up.cuh').write_text(reference(src))
    (out/'probe.cu').write_text(prefix+(HERE/'probe.inc').read_text())
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args,cwd=out,env=env,check=True)
    print('Ready')


if __name__ == '__main__':
    build()
