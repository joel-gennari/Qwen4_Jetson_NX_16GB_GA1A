"""Generate isolated PRMT kernels from T6. Check all packed selectors independently."""
from pathlib import Path
import hashlib
import os
import re
import shlex
import subprocess
import sys

root=Path(__file__).resolve().parent
t6=root.parent/'round6/t6'
iq=root.parent/'iq2'
t4=iq/'t4'
repo=root.parent.parent/'llama.cpp'
bench=root/'bench'
types=['iq2_xxs','iq2_xs','iq2_s']
pin='1f48d0c2dfbd2677bfd728649b71ef49e93afa80'

def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def replace(txt,old,new):
    if txt.count(old)!=1: raise ValueError(old)
    return txt.replace(old,new)

def array(name,vals):
    return f'static const __device__ uint32_t {name}[{len(vals)}] = {{\n'+','.join(f'0x{x:08x}u' for x in vals)+'};\n'

def tables(text):
    extra=''
    for t,count in zip(types,[256,512,1024]):
        header=f'GGML_TABLE_BEGIN(uint64_t, {t.replace("_","")}_grid, {count})'
        raw=text.split(header)[1].split('GGML_TABLE_END')[0]
        codes=[int(x,16) for x in re.findall('0x[0-9a-fA-F]{16}',raw)]
        if len(codes)!=count: raise ValueError(t)
        sel=[]
        for code in codes:
            mag=code.to_bytes(8,'little')
            packed=sum((8,25,43).index(m)<<(4*i) for i,m in enumerate(mag))
            sel.append(packed)
            for sign in range(256 if count==1024 else 128):
                bits=sign if count==1024 else sign | ((sign.bit_count()%2)<<7)
                flags=((bits&7)*0x924 & 0x444) | (((bits>>4)&7)*0x924 & 0x444)<<16 | ((bits&8)<<11) | ((bits&128)<<23)
                for i,m in enumerate(mag):
                    got=(8,25,43,None,-8,-25,-43,None)[((packed|flags)>>(4*i))&15]
                    if got!=(-m if bits>>i&1 else m): raise ValueError((t,code,bits,i))
        print('Verified selector groups',t,count*(256 if count==1024 else 128),flush=True)
        extra+=array('lut_'+t,sel)
    for width in (7,8):
        signs=[s if width==8 else s|((s.bit_count()%2)<<7) for s in range(1<<width)]
        extra+=array('flips'+str(width),[sum(((s>>k)&1)<<(4*k+2) for k in range(8)) for s in signs])
    return extra

def dot(packed,t):
    pos=packed.index('static __device__ __forceinline__ float expand_'+t+'(')
    fn=packed[pos:packed.index('\n}',pos)+2]
    xxs=t=='iq2_xxs'
    start=fn.index('        const int * grid_pos' if t=='iq2_s' else '        const uint2 grid_pos')
    end=fn.index('        const int u1 =',start) if xxs else fn.index('        const int u0 =',start)
    ids={'iq2_xxs':'aux8[k0/2]','iq2_xs':'q2[l0/2] & 511','iq2_s':'qs[l0/2] | ((qh << (8-l0)) & 0x300)'}
    lows={'iq2_xxs':'(aux32 >> (7*k0/2)) & 127','iq2_xs':'q2[l0/2] >> 9','iq2_s':'signs_packed_8[l0/2]'}
    n=8 if t=='iq2_s' else 7
    bits='low' if n==8 else 'low | ((__popc(low) & 1u) << 7)'
    body=f'''        const uint32_t mag=lut_{t}[{ids[t]}];
        const uint32_t low={lows[t]};
        const uint32_t bits={bits};
        const uint32_t flags=lookup ? flips{n}[low] :
            (((bits & 7u)*0x924u)&0x444u) | (((((bits>>4)&7u)*0x924u)&0x444u)<<16) | ((bits&8u)<<11) | ((bits&128u)<<23);
        const uint32_t perm=mag|flags;
        const int grid_{'0' if xxs else 'l'}=__byte_perm(0x002b1908u,0x00d5e7f8u,perm);
        const int grid_{'1' if xxs else 'h'}=__byte_perm(0x002b1908u,0x00d5e7f8u,perm>>16);
'''
    if xxs:
        body=body.replace('grid_','grid')
        body+='        const int u0 = get_int_b4(bq8_1[iqs/2].qs,k0);\n        sumi = ggml_cuda_dp4a(grid0,u0,sumi);\n'
    return 'template<bool lookup>\n'+fn[:start].replace('expand_'+t,'select_'+t)+body+fn[end:]+'\n'

def generate():
    packed=(t6/'packed.cuh').read_text()
    extra=tables((repo/'ggml/src/ggml-common.h').read_text())
    for t in types: extra+=dot(packed,t)
    down=packed[packed.rindex('template<ggml_type type>'):]
    down=down.replace('template<ggml_type type>', 'template<ggml_type type, bool lookup>').replace('t6_down','t7_down')
    for name,t in zip(['expand_iq2_xxs','expand_iq2_xs','vec_dot_iq2_s_q8_1'],types):
        down=replace(down,name,'select_'+t+'<lookup>')
    return packed+'\n'+extra+down

def compile_probe():
    bench.mkdir()
    (bench/'fast.cuh').write_text(generate())
    src=(t6/'mmvq.cu').read_text()
    a=src.index('template <ggml_type type, int c_rows_per_block, bool has_fusion = false>',src.index('// Dedicated MoE multi-token kernel'))
    up=src[a:src.index('\n}',a)+2]
    up=replace(up,'bool has_fusion = false','bool has_fusion, int mode')
    up=up.replace('get_mmvq_mmid_max_batch_for_device<type>()','4')
    a=up.index('    constexpr int vdr =')
    b=up.index('    const bool shared_expert',a)
    up=up[:a]+'''    constexpr int vdr=VDR_IQ2_XXS_Q8_1_MMVQ;
    constexpr int warp_size=ggml_cuda_get_physical_warp_size();
    constexpr auto vec_dot_q_cuda=mode==0 ? expand_iq2_xxs : select_iq2_xxs<mode==2>;
'''+up[b:]
    (bench/'up.cuh').write_text(up)
    ref=(iq/'parity.cu').read_text().split('// One thread')[0]
    ref=ref.replace('"packed.cuh"','"fast.cuh"').replace('"probe.cuh"','"up.cuh"')
    (bench/'probe.cu').write_text(ref+(root/'probe.inc').read_text())
    args=shlex.split((t4/'commands.txt').read_text().splitlines()[-1])
    args[-3:]=['probe.cu','-o','probe']
    (bench/'command').write_text(shlex.join(args)+'\n')
    subprocess.run(args,cwd=bench,check=True)
    print('ready',flush=True)

if __name__=='__main__':
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==pin
    assert sha(t6/'packed.cuh')=='49aaa6cff3f596f51a9d755ca43a1e5d9b9bb2c1cfef87fb2399f3ed2cb57aa3'
    assert sha(t6/'mmvq.cu')=='96e305fd1bed66fbbc96e0d7cb47544166c3a111534dde8bd4f5f05dca1b4b27'
    os.environ.update(TMPDIR=str(bench),CUDA_CACHE_PATH=str(bench/'cache'))
    compile_probe()
