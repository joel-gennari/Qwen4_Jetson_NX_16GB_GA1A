"""Rebuild Round 20 in a new directory from the clean pin, without loading a sidecar."""
from hashlib import sha256
from pathlib import Path
import sys


def change(text, begin, end, replacement):
    left = text.index(begin)
    right = text.index(end,left)
    return text[:left]+replacement+text[right:]


def patch(out):
    path = out/'src/models/qwen4exp.cpp'
    text = path.read_text()
    text = change(text,'    // loop files given as','    if (loop_start == 0',r"""
    // This private build only supports our matched scalar bridges, never a GGUF adapter.
    if (ml.get_weight(tn(LLM_TENSOR_LOOP_INFO, "weight").str().c_str())) {
        throw std::runtime_error("unexpected loop sidecar");
    }
    const int begin = std::atoi(std::getenv("PROBE_START"));
    GGML_ASSERT(n_phys == 40 && (begin == 0 || begin == 12 || begin == 16 || begin == 20));
    if (begin == 0) return;
    loop_start = begin;
    loop_end = begin + 8;
    loop_passes = 3;
    loop_cd_omega = 0.0f;
""")
    text = change(text,'    // workspace entry:', '    // LoopCD-Hidden',r"""
    const float carry = std::atof(std::getenv("PROBE_CARRY"));
    const float blend = std::atof(std::getenv("PROBE_BLEND"));
    GGML_ASSERT(carry >= 0 && carry <= 1 && blend >= 0 && blend <= 1);
    for (int p = 1; p < (int) m.loop_passes; ++p) {
        auto * signal = qwen4exp_loop_rms_match(ctx0, s_prev, anchor);
        auto * x = ggml_add(ctx0, anchor, ggml_scale(ctx0, ggml_sub(ctx0, signal, anchor), carry));
        for (int j = 0; j < width; ++j) {
            x = block(x, n_phys + (p - 1)*width + j);
        }
        s_prev = x;
    }
    auto * update = qwen4exp_loop_rms_match(ctx0, s_prev, s0);
    res_hc = ggml_add(ctx0, s0, ggml_scale(ctx0, ggml_sub(ctx0, update, s0), blend));

""")
    path.write_text('#include <cstdlib>\n'+text)


if __name__=='__main__':
    # Reuse the original clean-pin, patch hash, scheduler and Ninja flag checks.
    source = Path(sys.argv[1],'base.py').read_text()
    if sha256(source.encode()).hexdigest()!='b319de1e1dcfad9fae9313878f06506fa22a10aa53c48a261474e0e8502ff82b':
        raise ValueError('Use the reviewed Round 20 builder')
    source = source.replace(", ('adapter.gguf', ADAPTER)",'')
    source = source.replace("    os.chdir(source/'build')","    patch(out)\n    os.chdir(source/'build')")
    exec(compile(source,'base.py','exec'))
