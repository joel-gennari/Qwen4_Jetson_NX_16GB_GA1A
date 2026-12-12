"""Build the private expert-count experiment against Round 22's frozen loop library."""
from hashlib import sha256
from pathlib import Path
import shlex
import subprocess
import sys

PIN = '0a733585c297d74ee638ce221ca1615490239e5c129af23aa45c6767f8b71ee3'
POLICY = r"""
    // No tensor layout changes. This graph is exclusive to the IQ1_M test client.
    const char * mode = std::getenv("QWEN4_TOPK");
    GGML_ASSERT(mode && arch == LLM_ARCH_QWEN4EXP && n_expert == 256 && norm_w &&
                n_expert_used == 8 && !selected_experts_in && !cparams.moe_random_routing &&
                gating_op == LLAMA_EXPERT_GATING_FUNC_TYPE_SOFTMAX);
    const std::string policy(mode);
    GGML_ASSERT(policy=="8" || policy=="4" || policy=="4a" || policy=="16" || policy=="16a");
    const bool calibrated = policy.back()=='a';
    n_expert_used = std::atoi(mode);
    const int64_t ranked = calibrated && n_expert_used < 8 ? 8 : n_expert_used;
"""
WEIGHTS = r"""
    // Eq. 4 scales p_i / mass_r by mass_r / mass_8. Divide directly by mass_8.
    // For a reduction, use the first four columns only after obtaining the denominator.
    ggml_tensor * reference_mass = nullptr;
    if (calibrated) {
        auto * matrix = ggml_reshape_2d(ctx0, weights, ranked, n_tokens);
        auto * first_eight = ggml_view_2d(ctx0, matrix, 8, n_tokens, matrix->nb[1], 0);
        reference_mass = ggml_sum_rows(ctx0, ggml_cont(ctx0, first_eight));
        if (ranked > n_expert_used) {
            selected_experts = ggml_cont(ctx0, ggml_view_2d(ctx0, selected_experts, n_expert_used,
                                                            n_tokens, selected_experts->nb[1], 0));
            weights = ggml_cont(ctx0, ggml_view_2d(ctx0, matrix, n_expert_used, n_tokens, matrix->nb[1], 0));
        }
    }
"""


def patch(text):
    def replace(old,new):
        nonlocal text
        if text.count(old)!=1:
            raise ValueError(old)
        text = text.replace(old,new)
    replace('    // select experts\n',POLICY+'\n    // select experts\n')
    replace('ggml_argsort_top_k(ctx0, selection_probs, n_expert_used)',
            'ggml_argsort_top_k(ctx0, selection_probs, ranked)')
    marker = '    cb(weights, "ffn_moe_weights", il);'
    replace(marker,marker+'\n'+WEIGHTS)
    replace('ggml_tensor * weights_sum = ggml_sum_rows(ctx0, weights);',
            'ggml_tensor * weights_sum = calibrated ? reference_mass : ggml_sum_rows(ctx0, weights);')
    replace('const uint32_t n_expert_used_il = hparams.n_expert_used(il);',
            'const uint32_t n_expert_used_il = n_expert_used;')
    return '#include <cstdlib>\n'+text


def main(base,out):
    base,out = base.resolve(),out.resolve()
    graph = base/'src/llama-graph.cpp'
    if sha256(graph.read_bytes()).hexdigest()!=PIN:
        raise ValueError('Unexpected graph revision')
    source = out/graph.name
    source.write_text(patch(graph.read_text()))
    build = Path('llama.cpp/build')
    commands = subprocess.check_output(['ninja','-t','commands','llama'],cwd=build,text=True).splitlines()
    link, = [c for c in commands if ' -shared ' in c and ' -o bin/libllama.so.' in c]
    args = shlex.split(link.removeprefix(': && ').removesuffix(' && :'))
    args[args.index('-o')+1] = str(out/'libllama.so.1')
    changed = 0
    for i,obj in enumerate(args):
        if not obj.startswith('src/CMakeFiles/llama.dir/') or not obj.endswith('.o'):
            continue
        name = Path(obj).name
        args[i] = str(base/name)
        if name!='llama-graph.cpp.o':
            continue
        args[i] = str(out/name)
        line, = [c for c in commands if ' -o '+obj+' -c ' in c]
        flags = shlex.split(line)
        subprocess.run(flags[:1]+['-I'+str(base/'src')]+flags[1:flags.index('-MD')]+
                       ['-c',str(source),'-o',args[i]],cwd=build,check=True)
        changed += 1
    if changed!=1:
        raise ValueError('Unexpected object layout')
    subprocess.run(args,cwd=build,check=True)
    print(sha256((out/'libllama.so.1').read_bytes()).hexdigest())


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
