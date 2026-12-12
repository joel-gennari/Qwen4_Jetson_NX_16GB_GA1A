"""Instrument only the private DFlash2 selector and the greedy verifier."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess as sp

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unexpected source anchor '+old)
    return text.replace(old,new)


def draft(source):
    begin = source.index('struct common_speculative_impl_draft_dflash2 final')
    end = source.index('// LiliCorr:',begin)
    body = source[begin:end]
    start = '            int32_t predecessor = 0;'
    body = once(body,start,'''            shadow13::pending = {};
            const bool shadow_eligible = n_seq == 1 && n_block_tokens == 5 &&
                    !sample && !params.probabilistic && dp.temp == 0 && !dp.result_q &&
                    dp.prompt && dp.prompt->empty();
'''+start)
    push = '                result.push_back((llama_token) row[predecessor]);'
    body = once(body,push,'''                if (shadow_eligible) shadow13::pending.append(row,scores,top_k);
'''+push)
    return '#include "shadow.hpp"\n'+source[:begin]+body+source[end:]


def sampler(source):
    begin = source.index('std::vector<llama_token> common_sampler_sample_and_accept_n(')
    end = source.index('static float prob_of(',begin)
    body = source[begin:end]
    loop = '    size_t i = 0;'
    body = once(body,loop,'''    shadow13::counts shadow;
    const auto & opts = gsmpl->params;
    if (draft.empty() || draft.size() > size_t(shadow13::pending.width) ||
            opts.temp != 0 || opts.penalty_last_n != 64 || opts.penalty_present != 1.5f ||
            opts.penalty_repeat != 1 || opts.penalty_freq != 0 ||
            gsmpl->rbudget || gsmpl->grmr || !qwen4_compact::eligible(opts)) shadow.invalid = 1;
'''+loop)
    first = '        common_sampler_accept(gsmpl, id, true);\n\n        result.push_back(id);\n\n        // do not accept'
    body = once(body,first,'''        if (!shadow.invalid) {
            if (llama_vocab_is_eog(vocab, id)) {
                if (!shadow.diverged) ++shadow.checked;
            } else shadow.observe(shadow13::pending.rows[i], gsmpl->prev, opts.penalty_last_n,
                           opts.penalty_present, draft[i], id);
        }
'''+first)
    body = once(body,'    return result;', '    shadow.finish(int(draft.size()), int(result.size())-1);\n    return result;')
    return '#include "shadow.hpp"\n'+source[:begin]+body+source[end:]


def build():
    repo = ROOT/'llama.cpp'
    old = ROOT/'tune/compact'
    os.chdir(repo/'build')
    if sp.check_output(['git','rev-parse','HEAD'],text=True).strip() != PIN:
        raise ValueError('Unqualified upstream')
    sp.run(['git','diff','--exit-code','HEAD','--','../common'],check=True)
    ninja, = [s.split('=', 1)[1] for s in Path('CMakeCache.txt').read_text().splitlines()
              if s.startswith('CMAKE_MAKE_PROGRAM:FILEPATH=')]
    if Path(ninja).name != 'ninja':
        raise ValueError('Expected a Ninja build')
    commands = sp.check_output([ninja,'-t','commands','llama-server'],text=True).splitlines()
    ld = shlex.split((old/'commands.txt').read_text().splitlines()[-1])
    out = HERE/'lib'
    out.mkdir()
    ld[ld.index('-o')+1] = str(out/'libllama-common.so.1')
    for name, path, patch, digest in [
        ('sampling.cpp',old,sampler,'1a1a056192fd72defb4d39c9d02dddb4d1b13ad559b7bbbfe47d16d029b5834b'),
        ('speculative.cpp',repo/'common',draft,'dfe72774215ca3a30111af718fcad60dc4665fd49c43e3ca33ffdc61c2cf98d1')
    ]:
        raw = (path/name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('Unqualified '+name)
        (out/name).write_text(patch(raw.decode()))
        line, = [s for s in commands if s.endswith(' -c '+str(repo/'common'/name))]
        flags = shlex.split(line)
        obj = out/(name+'.o')
        previous = str(old/obj.name) if name=='sampling.cpp' else flags[flags.index('-o')+1]
        ld[ld.index(previous)] = str(obj)
        cc = flags[:flags.index('-MD')]+['-I'+str(HERE),'-I'+str(ROOT/'tune'),'-o',str(obj),'-c',str(out/name)]
        sp.run(cc,check=True)
    sp.run(ld,check=True)
    receipt = ''.join(hashlib.sha256((out/name).read_bytes()).hexdigest()+'  '+name+'\n'
                      for name in ('sampling.cpp','speculative.cpp','libllama-common.so.1'))
    (out/'qualification.txt').write_text(receipt)
    print(receipt, end='')
    print('Ready')


if __name__ == '__main__':
    build()
