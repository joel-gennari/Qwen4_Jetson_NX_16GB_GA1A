"""Make a disposable, single-sequence Qwen4 research build. Never patch in place."""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil

PIN = "1f48d0c2dfbd2677bfd728649b71ef49e93afa80"
HASHES = {
    "llama-kv-cache.cpp": "ff558c34f1812601b81b1b14d2b4f617ff993aabd0fc73ec358bdb5c6f67f500",
    "llama-kv-cache.h": "4c364a8cab3500428708582492ef8da4159c79e27566c7896ee5b5084bc714a6",
    "models/qwen4exp.cpp": "1aab3acced6a2e2d5edb5187e101b2e9fb66a21360d20966cd4f0fc737a10620",
}


def replace(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError(anchor)
    return text.replace(anchor, replacement)


def prepare(source, dest):
    if dest.exists() or source.resolve() in dest.resolve().parents:
        raise ValueError("use a new directory outside the source tree")
    files = {}
    for name, digest in HASHES.items():
        data = (source / "src" / name).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"expected {PIN} at {name}")
        files[name] = data.decode()
    header, cache, graph = "llama-kv-cache.h", "llama-kv-cache.cpp", "models/qwen4exp.cpp"
    h = '#include "hkv.h"\n' + files[header]
    h = replace(h, "class llama_kv_cache : public llama_memory_i {\npublic:", """class llama_kv_cache : public llama_memory_i {
public:
    std::map<int, hkv::Layer> pages;
    bool paged = false;""")
    files[header] = replace(h, "class llama_kv_cache_context : public llama_memory_context_i {\npublic:",
                            """class llama_kv_cache_context : public llama_memory_context_i {
public:
    hkv::Layer * pager(int il) const { return kv->paged ? &kv->pages.at(il) : nullptr; }""")
    c = files[cache]
    anchor = "    const uint32_t n_layer = hparams.n_layer_all;"
    c = replace(c, anchor, anchor + """
    paged = model.arch == LLM_ARCH_QWEN4EXP && !is_indexer && !hparams.is_mla() && hkv::enabled();
    if (paged) {
        GGML_ASSERT(!other && n_seq_max == 1 && !v_trans && !n_swa);
        GGML_ASSERT(type_k == GGML_TYPE_F16 && type_v == GGML_TYPE_F16);
        GGML_ASSERT(hparams.indexer_kpool == 4 && hparams.indexer_top_k == 2048);
    }""")
    a, b = c.index("        const bool has_k = true;"), c.index("        map_layer_ids[il] = layers.size();", c.index("        const bool has_k = true;"))
    c = c[:a] + """        if (paged) {
            GGML_ASSERT(n_embd_k_gqa == 512 && n_embd_v_gqa == 512 && hparams.dsv4_compress_ratios[il] == 4);
            pages.emplace(std::piecewise_construct, std::forward_as_tuple(il), std::forward_as_tuple());
        }
        const uint32_t physical = paged ? 1 : kv_size;
""" + c[a:b].replace("kv_size", "physical") + c[b:]
    for method in ("state_write", "state_read_sinfo", "get_k", "get_v", "cpy_k", "cpy_v", "seq_add", "seq_div"):
        start = c.index("{", c.index("llama_kv_cache::" + method + "(")) + 1
        c = c[:start] + '\n    GGML_ASSERT(!paged && "unsupported HKV operation");' + c[start:]
    anchor = "void llama_kv_cache::clear(bool data) {"
    files[cache] = replace(c, anchor, anchor + "\n    for (auto & entry : pages) entry.second.reset();")
    g = files[graph]
    # Emit one native QSA row list per query, including padded -1 cells.
    anchor = "    // flash attention requires an f16 mask"
    g = replace(g, anchor, """    if (hkv::enabled()) {
        GGML_ASSERT((n_tokens <= 8 || (n_tokens <= 128 && inp_kpool->n_kv <= 8192)) && cparams.n_seq_max == 1);
        const auto count = llm_graph_input_kpool::n_sel_rows(inp_kpool->n_sel, 1);
        *sel_rows = qsa_top_k_rows(ctx0, top_k, score, inp_kpool->pool_idxs, inp_kpool->tail_idxs,
                inp_kpool->n_kv, count, 1, GGML_TYPE_I32);
        return *sel_rows;
    }

""" + anchor)
    anchor = "    if (sel) {\n        cur = build_attn_qsa("
    files[graph] = replace(g, anchor, """    if (auto * layer = inp->mctx->pager(il)) {
        GGML_ASSERT(sel_rows && sel_rows == sel);
        ggml_build_forward_expand(gf, inp->get_v_idxs());
        cur = hkv::attention(ctx0, layer, Qcur, Kcur, Vcur, inp->get_k_idxs(), sel_rows, kq_scale, inp_kpool->n_kv);
    } else if (sel) {
        cur = build_attn_qsa(""")
    shutil.copytree(source, dest, symlinks=True, ignore=shutil.ignore_patterns(".git", "build", "b", "*.gguf"))
    for name, text in files.items():
        out = dest / "src" / name
        if out.resolve() != dest.resolve() / "src" / name:
            raise ValueError("unexpected link in source")
        out.write_text(text)
    with (dest / "src/hkv.h").open("xb") as out:
        out.write(Path(__file__).with_name("hkv.h").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    prepare(args.source, args.dest)
