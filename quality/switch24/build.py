"""Build a private, request-selectable derivative of the qualified r6 server."""
from hashlib import sha256
from pathlib import Path
import shlex
import subprocess

PIN = '1f48d0c2dfbd2677bfd728649b71ef49e93afa80'
R6 = 'a380767ff4b3791b4dd7ba1993f0102932ad57017847f80ecc504baefd1ac61a'


def patch(src):
    def add(anchor,after):
        nonlocal src
        if src.count(anchor)!=1:
            raise ValueError('Unexpected source anchor '+anchor)
        src=src.replace(anchor,anchor+after)
    # Only the task-local copy is used. -1 means leave the original limit alone.
    add('            auto & types = task.params.speculative.types;', r"""
            auto & cap = task.params.speculative.draft.n_max;
            cap = -1;
            if (data.contains("qwen4_depth")) {
                const auto & depth = data.at("qwen4_depth");
                if (!depth.is_number_integer() || depth.get<int64_t>() < 0 || depth.get<int64_t>() > 4) {
                    throw std::invalid_argument("qwen4_depth must be an integer from 0 through 4");
                }
                cap = depth.get<int>();
            }""")
    add('        int n_draft_max = n_ctx - prompt.n_tokens() - 2;', """
        const int cap = task->params.speculative.draft.n_max;
        if (cap >= 0) {
            n_draft_max = std::min(n_draft_max, cap);
        }""")
    add('        { "default_generation_settings", default_generation_settings_for_props },',
        '\n        { "qwen4_depth_max", 4 },')
    add('    server_slot_stats stats;', """
    int qwen4_peak = 0;
    int qwen4_rounds = 0;""")
    add('        stats = {};','\n        qwen4_peak = qwen4_rounds = 0;')
    add('            slot.stats.n_draft_tokens += draft.size();', """
            slot.qwen4_peak = std::max(slot.qwen4_peak, (int) draft.size());
            ++slot.qwen4_rounds;""")
    add('        const int32_t n_draft_total       = stats.n_draft_tokens;', r"""
        if (task) {
            SLT_INF(*this, "qwen4_depth=%d rounds=%d peak=%d proposed=%d accepted=%d\n",
                task->params.speculative.draft.n_max, qwen4_rounds, qwen4_peak, n_draft_total, (int) stats.n_draft_accepted);
        }""")
    return src


def build():
    out=Path(__file__).resolve().parent
    src=Path('router/r6/server-context.cpp')
    if sha256(src.read_bytes()).hexdigest()!=R6 or (out/'libllama-server-impl.so').exists():
        raise ValueError('Check the frozen r6 source and use a fresh output directory')
    root=Path('llama.cpp').resolve()
    cwd=root/'build'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()!=PIN:
        raise ValueError('Unexpected revision')
    subprocess.run(['git','diff','--exit-code','HEAD','--','tools/server','common'],cwd=root,check=True)
    changed=out/'server-context.cpp'
    changed.write_text(patch(src.read_text()))
    commands=subprocess.check_output(['ninja','-t','commands','llama-server'],cwd=cwd,text=True).splitlines()
    compile_line,=[c for c in commands if c.endswith(' -c '+str(root/'tools/server/server-context.cpp'))]
    link_line,=[c for c in commands if ' -o bin/libllama-server-impl.so ' in c]
    flags=shlex.split(compile_line)
    obj=out/'server-context.cpp.o'
    inc=['-I'+str(Path(d).resolve()) for d in ('router','router/r6')]
    subprocess.run(flags[:flags.index('-MD')]+inc+['-o',str(obj),'-c',str(changed)],cwd=cwd,check=True)
    link=shlex.split(link_line.removeprefix(': && ').removesuffix(' && :'))
    target=out/'libllama-server-impl.so'
    link[link.index('-o')+1]=str(target)
    link.insert(link.index('tools/server/libserver-context.a'),str(obj))
    subprocess.run(link,cwd=cwd,check=True)
    print(sha256(target.read_bytes()).hexdigest())


if __name__=='__main__':
    build()
