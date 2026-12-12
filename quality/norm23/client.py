"""Apply small measurement changes to the checked-in Round 22 standalone client."""
from pathlib import Path
import sys


def client(src):
    left = src.index('    int slot;')
    right = src.index('    return true;',left)
    src = src[:left]+r'''    int slot;
    const bool raw = sscanf(t->name,"ffn_moe_weights-%d",&slot)==1;
    if (!raw && sscanf(t->name,"ffn_moe_weights_norm-%d",&slot)!=1) return false;
    if (std::string(t->name)!=(raw ? "ffn_moe_weights-" : "ffn_moe_weights_norm-")+std::to_string(slot)) return false;
    if (ask) return true;
    assert(t->type==GGML_TYPE_F32 && ggml_is_contiguous(t));
    auto &out = *static_cast<std::ofstream *>(data);
    const auto width = raw ? t->ne[1] : t->ne[0];
    const auto count = ggml_nelements(t);
    std::vector<float> values(count);
    ggml_backend_tensor_get(t,values.data(),0,count*sizeof(float));
    out << (raw ? "raw" : "norm") << " " << slot << " " << width;
    out.precision(9);
    for (auto val : values) out << " " << val;
    out << "\n";
'''+src[right:]
    return src.replace('setenv("PROBE_CARRY",carry.c_str(),1);','setenv("QWEN4_TOPK",carry.c_str(),1);')


if __name__=='__main__':
    print(client(Path(sys.argv[1]).read_text()))
