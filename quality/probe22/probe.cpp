// Isolated raw-completion client. Only synthetic strings from the local driver.
#ifdef NDEBUG
#error This experimental client requires assertion checks
#endif
#include "llama.h"
#include "ggml-backend.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

using tokens = std::vector<llama_token>;

static tokens encode(const llama_vocab *v, const std::string &s) {
    tokens ids(512);
    int n = llama_tokenize(v, s.data(), s.size(), ids.data(), ids.size(), false, false);
    assert(n > 0 && n < 480);
    ids.resize(n);
    return ids;
}

static bool observe(ggml_tensor *t, bool ask, void *data) {
    int slot;
    if (sscanf(t->name, "ffn_moe_topk-%d", &slot) != 1) return false;
    if (ask) return true;
    assert(t->type == GGML_TYPE_I32 && t->ne[0] == 8 && t->nb[0] == 4);
    auto &out = *static_cast<std::ofstream *>(data);
    out << slot << " " << t->ne[1];
    for (int j = 0; j < t->ne[1]; ++j) {
        int32_t ids[8];
        ggml_backend_tensor_get(t, ids, j*t->nb[1], sizeof(ids));
        for (int x : ids) out << " " << x;
    }
    out << "\n";
    return true;
}

int main(int argc, char **argv) {
    assert(argc == 1 || argc == 2);
    setenv("PROBE_CARRY","0,0,0,0",1);
    setenv("PROBE_BLEND","0.5",1);
    llama_backend_init();
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 999;
    mp.load_mode = LLAMA_LOAD_MODE_MMAP;
    mp.lazy_mode = LLAMA_LAZY_MODE_ON;
    const char *paths[] = {"models/Qwen4-35B-A3B-UD-IQ1_M-00001-of-00002.gguf","models/ple-IQ4_NL.gguf"};
    const bool wide = getenv("ORIGINAL_LOOP") != nullptr;
    const char *original[] = {paths[0],paths[1],"lab-20-build/adapter.gguf"};
    llama_model_kv_override overrides[2] = {};
    if (wide) {
        overrides[0].tag = LLAMA_KV_OVERRIDE_TYPE_INT;
        strcpy(overrides[0].key,"qwen4exp.loop.count");
        overrides[0].val_i64 = 3;
        mp.kv_overrides = overrides;
    }
    auto *model = wide ? llama_model_load_from_splits(original,3,mp)
                       : llama_model_load_from_splits(paths,2,mp);
    assert(model);
    auto *v = llama_model_get_vocab(model);
    auto cp = llama_context_default_params();
    cp.n_ctx = 4096;
    cp.n_batch = 512;
    cp.n_ubatch = 128;
    cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
    std::ofstream trace;
    if (argc == 2) {
        trace.open(argv[1]);
        assert(trace);
        cp.cb_eval = observe;
        cp.cb_eval_user_data = &trace;
    }
    auto *ctx = llama_init_from_model(model,cp);
    assert(ctx);
    std::cout << "ready" << std::endl;
    std::string carry, blend, text;
    int steps, label;
    while (std::cin >> carry >> blend >> steps >> label >> text) {
        setenv("PROBE_CARRY",carry.c_str(),1);
        setenv("PROBE_BLEND",blend.c_str(),1);
        assert(steps >= 1 && steps <= 128);
        std::string prompt;
        for (size_t i=0; i<text.size(); i+=2) prompt += char(std::stoi(text.substr(i,2), nullptr,16));
        tokens ids = encode(v,prompt);
        llama_memory_clear(llama_get_memory(ctx),true);
        if (trace.is_open()) trace << "begin " << ids.size() << "\n";
        std::cout << ids.size();
        int n = llama_vocab_n_tokens(v);
        for (int i=0; i<steps; ++i) {
            if (trace.is_open()) trace << "step " << i << "\n";
            if (llama_decode(ctx,llama_batch_get_one(ids.data(),ids.size())) != 0) return 2;
            auto *logits = llama_get_logits_ith(ctx,-1);
            assert(logits);
            int best = std::max_element(logits,logits+n)-logits;
            if (label >= 0) {
                double sum = 0;
                for (int k=0; k<n; ++k) sum += std::exp(double(logits[k]-logits[best]));
                auto target = encode(v,std::to_string(label));
                assert(target.size()==1 && std::isfinite(sum));
                std::cout << " " << std::log(sum)+logits[best]-logits[target[0]]
                          << " " << (best == target[0]);
            }
            if (llama_vocab_is_eog(v,best)) { std::cout << " stop"; break; }
            char piece[4096];
            int len = llama_token_to_piece(v,best,piece,sizeof(piece),0,false);
            assert(len > 0);
            std::cout << " ";
            for (int j=0; j<len; ++j) {
                char hex[3];
                snprintf(hex,sizeof(hex),"%02x",(unsigned char)piece[j]);
                std::cout << hex;
            }
            if (memchr(piece,'\n',len)) break;
            ids.assign(1,best);
        }
        if (trace.is_open()) trace.flush();
        std::cout << std::endl;
    }
    llama_free(ctx);
    llama_model_free(model);
    llama_backend_free();
}
