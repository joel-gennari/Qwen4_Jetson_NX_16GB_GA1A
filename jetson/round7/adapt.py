"""Recompile only the speculative unit. Keep the pinned compact sampler."""
import hashlib, shlex, subprocess as sp, sys, os
from pathlib import Path
here=Path(__file__).resolve().parent
base=here.parent
sys.path.insert(0,str(base/'router'))
import build
repo=base/'llama.cpp'

def patch(source):
    begin=source.index('struct common_speculative_impl_draft_dflash2 final')
    end=source.index('// LiliCorr:',begin)
    part=source[begin:end]
    def change(old,new):
        nonlocal part
        if part.count(old)!=1: raise ValueError(old)
        part=part.replace(old,new)
    change('    int32_t selector_top_k', '''    q4_depth state;
    void accept(llama_seq_id seq_id, uint16_t count, bool other) override {
        if (seq_id==0 && !other) state.feedback(count);
    }
    int32_t selector_top_k''')
    change('dflash2_seed[seq_id] = -1;', 'dflash2_seed[seq_id] = -1;\n            state = {};')
    change('const int32_t n_draft = params.n_max;', '''state.active = n_seq == 1 && params.n_max == 4 && dp.temp == 0.0f &&
                    !params.probabilistic && !dp.result_q && dp.prompt && dp.prompt->empty();
            const int32_t n_draft = state.active ? state.depth : params.n_max;
            if (state.active && state.rounds == 0) {
                fprintf(stderr, "q4_depth=%d\\n", n_draft);
            }''')
    return '#include "depth.hpp"\n'+source[:begin]+part+source[end:]

if __name__=='__main__':
    os.chdir(repo/'build')
    assert build.run(['git','rev-parse','HEAD'])==build.pin
    sp.run(['git','diff','--exit-code','HEAD','--','../common'],check=True)
    sp.run(['sha256sum','--quiet','-c','fast.sha256'],cwd=base,check=True)
    src=repo/'common/speculative.cpp'
    dest=here/'adaptive'
    dest.mkdir()
    changed=dest/src.name
    changed.write_text(patch(src.read_text()))
    line,=[l for l in build.run(['ninja','-t','commands','llama-server']).splitlines() if l.endswith(' -c '+str(src))]
    flags=shlex.split(line)
    obj=dest/(src.name+'.o')
    cc=flags[:flags.index('-MD')]+['-I'+str(here),'-o',str(obj),'-c',str(changed)]
    old=base/'tune/compact'
    ld=shlex.split((old/'commands.txt').read_text().splitlines()[-1])
    lib=dest/'libllama-common.so.1'
    ld[ld.index('-o')+1]=str(lib)
    ld[ld.index(flags[flags.index('-o')+1])]=str(obj)
    assert str(old/'sampling.cpp.o') in ld
    (dest/'commands.txt').write_text(shlex.join(cc)+'\n'+shlex.join(ld)+'\n')
    for cmd in [cc,ld]: sp.run(cmd,check=True)
    for f in [here/'depth.hpp',changed,lib]:
        print(hashlib.sha256(f.read_bytes()).hexdigest(), f.name)
