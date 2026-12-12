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

def sampler_patch(source, profile=False):
    text = '#include "compact.hpp"\n' + source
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
    if not profile:
        return text

    # Time one entire sample, even when grammar rejection rebuilds candidates.
    text = '#include "sampler_profile.hpp"\n' + text
    text = once(text, 'void set_logits(struct llama_context * ctx, int idx) {',
                'void set_logits(struct llama_context * ctx, int idx, qwen4_profile::sample & trace) {')
    call = '    gsmpl->set_logits(ctx, idx);'
    if text.count(call) != 2:
        raise ValueError('Unexpected sampling calls')
    text = text.replace(call, '    qwen4_profile::sample trace;\n' + call, 1)
    text = text.replace(call, '    gsmpl->set_logits(ctx, idx, trace);')
    text = once(text, '                    cur_p = {cur.data(), cur.size(), -1, false};',
                '                    trace.route = qwen4_profile::compact;\n'
                '                    cur_p = {cur.data(), cur.size(), -1, false};')
    return once(text, anchor, '''            trace.route = grmr ? qwen4_profile::grammar :
                !qwen4_compact::eligible(params) ? qwen4_profile::unsupported :
                rbudget ? qwen4_profile::budget(rbudget) : qwen4_profile::collect_failed;
''' + anchor)

def main(kind, name):
    if not re.fullmatch('[a-z0-9_-]+',name): raise ValueError(name)
    if kind == 'sampler-profile' and not re.fullmatch('probe_[a-z0-9_]+',name):
        raise ValueError('Use a fresh probe_ name')
    os.chdir(repo/'build')
    if router.run(['git','rev-parse','HEAD']) != router.pin:
        raise RuntimeError('Unexpected llama.cpp revision')
    sp.run(['git','diff','--exit-code','HEAD','--','../tools/server','../common'],check=True)
    dest = home/name
    dest.mkdir()
    if kind == 'server':
        src, text = server()
        (dest/'actions.hpp').write_text(router.actions())
        lib = 'libllama-server-impl.so'
    elif kind in ('sampler', 'sampler-profile'):
        src = repo/'common/sampling.cpp'
        text = sampler_patch(src.read_text(), profile=kind == 'sampler-profile')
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
