from pathlib import Path
import subprocess as sp, shlex,sys,os
here=Path(__file__).resolve().parent
repo=here.parent.parent/'llama.cpp'
src=repo/'ggml/src/ggml-cuda'
build=repo/'build'
pin='1f48d0c2dfbd2677bfd728649b71ef49e93afa80'
assert sp.check_output(['git','rev-parse','HEAD'],text=True,cwd=repo).strip()==pin
lines=sp.check_output(['ninja','-t','commands','ggml-cuda'],cwd=build,text=True).splitlines()
line,=[x for x in lines if ' -c '+str(src/'mmq-few.cu')+' ' in x]
flags=shlex.split(line)
orig=(src/'mmq-few.cu').read_text()
assert any('sm_87' in x for x in flags)
import hashlib
if sys.argv[1:] not in ([], ['backend']): raise SystemExit('Use no args or backend')
backend=bool(sys.argv[1:])
out=here/('t5' if backend else 'bench')
out.mkdir()
os.environ.update(TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
base_args=flags[:flags.index('-MD')]+['-I'+str(src),'-I'+str(out),'-I'+str(here)]
def sha(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for block in iter(lambda:f.read(2**20),b''): h.update(block)
        return h.hexdigest()

header=here/'single.cuh'
if not backend:
    (out/'base.cuh').write_text(orig[:orig.index('// RDNA version with WMMA')]+'\n#endif\n')
    args=base_args+[str(here/'probe.cu'),'-o','probe']
    (out/'command').write_text(shlex.join(args))
    sp.run(args,cwd=out,check=True)
    (out/'kernel.sha256').write_text(sha(header)+'\n')
else:
    t4=here.parent/'iq2/t4'
    assert sha(t4/'candidate.so')=='0e1891103b8e8ae6c44a3d3395ca4964e7b76dfd8c3763c4e5abdd101d4eeb26'
    assert sha(header)==(here/'bench/kernel.sha256').read_text().strip()
    log=(here/'run.log').read_text()
    for n in (12288,65536,248320): assert f'OK rows {n} parity all six' in log
    assert 'FAIL' not in log
    anchor='// RDNA version with WMMA'
    assert orig.count(anchor)==1
    orig=orig.replace(anchor,'#include "single.cuh"\n'+anchor)
    pos=orig.index('    const int nbytes_shared = mmq_few_nbytes_shared',orig.index('static void launch_mul_mat_q_few('))
    code='''    if constexpr (type==GGML_TYPE_Q4_K && ncg==1 && nmt==1 && !has_ids && !fp4) {
        if (ggml_cuda_info().devices[ctxdev].cc==870 && warp_size==32 &&
            ne00==2048 && nb01==1152 && ne02==1 && ne03==1 && ne12==1 && ne13==1 &&
            ne1>=1 && ne1<=8 && (ne01==12288 || ne01==65536 || ne01==248320) &&
            (uintptr_t(src0->data)%16)==0 && mmq_few_is_constant(src0)) {
            const auto p=ggml_cuda_kernel_launch_params(dim3(ne01/16), dim3(32,4), 18944, stream);
            ggml_cuda_kernel_launch(single2048<4>, p, (const char *)src0->data, src1_q,
                (float *)dst->data, (int)ne1, (int)(nb1/sizeof(float)));
            return;
        }
    }
'''.replace('[ctxdev]','[ggml_cuda_get_device()]')
    (out/'mmq-few.cu').write_text(orig[:pos]+code+orig[pos:])
    args=base_args+['-c','mmq-few.cu','-o','mmq-few.o']
    ld=shlex.split((t4/'commands.txt').read_text().splitlines()[1])
    obj=str(build/flags[flags.index('-o')+1])
    assert ld.count(obj)==1 and str(t4/'mmvq.o') in ld and ld[0]=='/usr/bin/g++'
    ld[ld.index(obj)]=str(out/'mmq-few.o')
    ld[ld.index('-o')+1]=str(out/'candidate.so')
    (out/'commands.txt').write_text(shlex.join(args)+'\n'+shlex.join(ld)+'\n')
    for cmd in [args,ld]:
        print('Building',cmd[cmd.index('-o')+1],flush=True)
        sp.run(cmd,cwd=out,check=True)
    report=''.join(sha(f)+'  '+f.name+'\n' for f in [header,out/'mmq-few.cu',t4/'mmvq.o',out/'candidate.so'])
    (out/'qualification.txt').write_text(report)
    print(report)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
print('ready')
