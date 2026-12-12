"""On Jetson, rebuild only the private Qwen4 unity unit against the matched Round 22 objects."""
from hashlib import sha256
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

UPDATE = r"""
    // Two routed steps. Attention and the shared expert execute once.
    if (il==21 || il==23 || il==25 || il==27) {
        const float blend = std::atof(std::getenv("PROBE_BLEND"));
        if (blend > 0) {
            float a[4];
            GGML_ASSERT(std::sscanf(std::getenv("PROBE_CARRY"), "%f,%f,%f,%f", a,a+1,a+2,a+3)==4);
            const float alpha = a[(il-21)/2];
            auto rms = [&](ggml_tensor * x) {
                return ggml_sqrt(ctx0, ggml_scale_bias(ctx0, ggml_mean(ctx0, ggml_sqr(ctx0,x)), 1.0f, 1e-6f));
            };
            auto match = [&](ggml_tensor * x, ggml_tensor * target) {
                return ggml_mul(ctx0, x, ggml_div(ctx0,rms(target),rms(x)));
            };
            auto * feedback = match(moe_out,cur);
            auto * input2 = match(ggml_add(ctx0,cur,ggml_scale(ctx0,feedback,0.25f)),cur);
            // Only the routing projection sees this fitted per-layer feedback coefficient.
            auto * route2 = ggml_add(ctx0,input2,ggml_scale(ctx0,feedback,alpha));
            auto * logits2 = build_lora_mm(model.layers[il].ffn_gate_inp,route2);
            auto * second = build_moe_ffn(input2,model.layers[il].ffn_gate_inp,
                model.layers[il].ffn_up_exps,model.layers[il].ffn_gate_exps,model.layers[il].ffn_down_exps,
                nullptr,n_expert,n_expert_used,LLM_FFN_SILU,true,hparams.expert_weights_scale,
                LLAMA_EXPERT_GATING_FUNC_TYPE_SOFTMAX,il,logits2,model.layers[il].ffn_gate_up_exps);
            auto * delta = ggml_sub(ctx0,match(second,moe_out),moe_out);
            moe_out = ggml_add(ctx0,moe_out,ggml_scale(ctx0,delta,blend));
            cb(moe_out,"expert_update",il);
        }
    }
"""


def main(base,out):
    base,out = base.resolve(),out.resolve()
    file = 'src/models/qwen4exp.cpp'
    if sha256((base/file).read_bytes()).hexdigest()!='3648bd7dbabc5c600cc26c039ebd2b2e05756ec40b89fb6a3a32650861132219':
        raise ValueError('Unexpected placement source')
    shutil.copytree(base/'src',out/'src')
    text = (out/file).read_text()
    marker = '    // shared experts, as in the Qwen3Next reference'
    if text.count(marker)!=1:
        raise ValueError('Changed block')
    (out/file).write_text('#include <cstdio>\n'+text.replace(marker,UPDATE+marker))
    build = Path('llama.cpp/build')
    commands = subprocess.check_output(['ninja','-t','commands','llama'],cwd=build,text=True).splitlines()
    link, = [c for c in commands if ' -shared ' in c and ' -o bin/libllama.so.' in c]
    args = shlex.split(link.removeprefix(': && ').removesuffix(' && :'))
    args[args.index('-o')+1] = str(out/'libllama.so.1')
    changed = 0
    for i,obj in enumerate(args):
        if not obj.startswith('src/CMakeFiles/llama.dir/') or not obj.endswith('.o'):
            continue
        src = base/Path(obj).name
        args[i] = str(src)
        unit = src.with_suffix('')
        if unit.suffix!='.cxx' or file not in unit.read_text():
            continue
        args[i] = str(out/src.name)
        copy = out/unit.name
        copy.write_text(unit.read_text().replace(str(base),str(out)))
        line, = [c for c in commands if ' -o '+obj+' -c ' in c]
        flags = shlex.split(line)
        subprocess.run(flags[:1]+['-I'+str(out/'src')]+flags[1:flags.index('-MD')]+
                       ['-c',str(copy),'-o',args[i]],cwd=build,check=True)
        changed += 1
    if changed!=1:
        raise ValueError('Unexpected unity layout')
    subprocess.run(args,cwd=build,check=True)
    print(sha256((out/'libllama.so.1').read_bytes()).hexdigest())


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
