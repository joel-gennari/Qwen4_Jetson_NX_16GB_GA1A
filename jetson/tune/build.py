"""Private server and sampling builds, pinned to the automatic routing snapshot."""
from pathlib import Path
import hashlib
import os
import shlex
import subprocess as sp
import sys
import re

home = Path(__file__).resolve().parent
root = home.parent
repo = root / 'llama.cpp'
sys.path.insert(0,str(root/'router'))
import build as router

def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError(anchor)
    return text.replace(anchor, replacement)

def server():
    src = repo/'tools/server/server-context.cpp'
    text = router.patch(src.read_text())
    start = text.index('                // the recurrent snapshots are only guaranteed')
    end = text.index('                // check for partial draft acceptance',start)
    test = text[start:end]
    assert test.count('const bool use_ckpt_tgt') == 1
    text = once(text, test, '')
    old = '                common_sampler_ptr smpl_save(common_sampler_clone(slot.smpl.get()));'
    text = once(text, old, test + '                common_sampler_ptr smpl_save(use_ckpt_tgt ? common_sampler_clone(slot.smpl.get()) : nullptr);')
    assert text.count('smpl_save') == 2
    return src, text

def sampler():
    src = repo/'common/sampling.cpp'
    text = '#include "compact.hpp"\n' + src.read_text()
    anchor = '            cur.resize(n_vocab);'
    text = once(text,anchor,'''            if (!grmr && !rbudget && qwen4_compact::eligible(params)) {
                int32_t suppressed = 0;
                llama_vocab_get_suppress_tokens(vocab, &suppressed);
                if (qwen4_compact::collect(logits, n_vocab, params.top_k, suppressed, params.penalty_present, cur)) {
                    cur_p = {cur.data(), cur.size(), -1, false};
                    return;
                }
            }
''' + anchor)
    return src,text

def main(kind, name):
    if not re.fullmatch('[a-z0-9_-]+',name): raise ValueError(name)
    os.chdir(repo/'build')
    assert router.run(['git','rev-parse','HEAD'])==router.pin
    sp.run(['git','diff','--exit-code','HEAD','--','../tools/server','../common'],check=True)
    dest = home/name
    dest.mkdir()
    if kind == 'server':
        src, text = server()
        (dest/'actions.hpp').write_text(router.actions())
        lib = 'libllama-server-impl.so'
    elif kind == 'sampler':
        src, text = sampler()
        lib = 'libllama-common.so.1'
    else: raise ValueError(kind)
    changed = dest/src.name
    changed.write_text(text)
    commands = router.run(['ninja','-t','commands','llama-server']).splitlines()
    c, = [line for line in commands if line.endswith(' -c '+str(src))]
    link, = [line for line in commands if ' -shared ' in line and ' -o bin/'+lib in line]
    flags = shlex.split(c)
    obj = dest/(src.name+'.o')
    compile_args = flags[:flags.index('-MD')] + ['-I'+str(home),'-I'+str(root/'router'),'-I'+str(dest),'-o',str(obj),'-c',str(changed)]
    ld = shlex.split(link.removeprefix(': && ').removesuffix(' && :'))
    ld[ld.index('-o')+1] = str(dest/lib)
    if kind == 'server':
        ld.insert(ld.index('tools/server/libserver-context.a'),str(obj))
    else:
        ld[ld.index(flags[flags.index('-o')+1])] = str(obj)
    (dest/'commands.txt').write_text(shlex.join(compile_args)+'\n'+shlex.join(ld)+'\n')
    sp.run(compile_args,check=True)
    sp.run(ld,check=True)
    for f in (changed,dest/lib):
        print(hashlib.sha256(f.read_bytes()).hexdigest(), f.name)

if __name__ == '__main__':
    main(*sys.argv[1:])
