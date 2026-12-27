// A small synthetic Qwen4 graph with real head geometry. No tokenizer or files.
#include "llama.h"
#include "ggml-backend.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <random>
#include <string>
#include <vector>

static void init(ggml_tensor * t, void * seed) {
    std::vector<float> weights(ggml_nelements(t));
    auto & rng = *static_cast<std::mt19937 *>(seed);
    for (float & w : weights)
        w = std::strstr(t->name, "norm") ? 1.f : (int(rng()%20001)-10000)*0.000005f;
    // The recurrent decay parameter represents -exp(A_log). Positive values explode.
    if (std::strstr(t->name, ".ssm_a") && !std::strstr(t->name, ".ssm_alpha"))
        for (float & w : weights) w = -0.5f;
    ggml_backend_tensor_set(t, weights.data(), 0, ggml_nbytes(t));
}

int main() {
    llama_backend_init();
    auto * m = gguf_init_empty();
    gguf_set_val_str(m, "general.architecture", "qwen4exp");
    gguf_set_val_str(m, "tokenizer.ggml.model", "none");
    auto field = [&](const char * key, int n) {
        gguf_set_val_u32(m, (std::string("qwen4exp.")+key).c_str(), n);
    };
    field("vocab_size", 256);
    field("context_length", 4096);
    field("embedding_length", 128);
    field("feed_forward_length", 256);
    field("block_count", 2);
    field("full_attention_interval", 2);
    field("attention.head_count", 16);
    field("attention.head_count_kv", 2);
    field("attention.key_length", 256);
    field("attention.value_length", 256);
    field("attention.indexer.head_count", 4);
    field("attention.indexer.key_length", 128);
    field("attention.indexer.top_k", 2048);
    uint32_t ratios[] = {0,4};
    gguf_set_arr_data(m, "qwen4exp.attention.compress_ratios", GGUF_TYPE_UINT32, ratios, 2);
    field("hyper_connection.count", 2);
    field("hyper_connection.low_rank", 16);
    field("ssm.conv_kernel", 4);
    field("ssm.inner_size", 128);
    field("ssm.state_size", 128);
    field("ssm.time_step_rank", 1);
    field("ssm.group_count", 1);
    field("rope.dimension_count", 64);
    uint32_t sections[] = {16,8,8,0};
    gguf_set_arr_data(m, "qwen4exp.rope.dimension_sections", GGUF_TYPE_UINT32, sections, 4);
    gguf_set_val_f32(m, "qwen4exp.attention.layer_norm_rms_epsilon", 1e-5f);
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 0;
    ggml_backend_dev_t devices[] = {nullptr, nullptr};
    if (std::getenv("HKV_CUDA")) {
        devices[0] = ggml_backend_dev_by_name("CUDA0");
        if (!devices[0]) {
            std::fprintf(stderr, "CUDA0 unavailable\n");
            return 8;
        }
        mp.devices = devices;
        mp.n_gpu_layers = 99;
    }
    std::mt19937 rng(27);
    auto * model = llama_model_init_from_user(m, init, &rng, mp);
    if (!model) return 2;
    auto cp = llama_context_default_params();
    if (std::getenv("HKV_HYBRID")) cp.type_k = cp.type_v = GGML_TYPE_Q8_0;
    cp.n_ctx = 4096;
    const bool wide = std::getenv("HKV_WIDE");
    cp.n_batch = cp.n_ubatch = wide ? 128 : 8;
    cp.n_threads = cp.n_threads_batch = 2;
    cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
    auto * ctx = llama_init_from_model(model, cp);
    if (!ctx) return 3;
    auto * batch = llama_batch_ext_init(ctx);
    llama_pos pos = 0;
    const int steps = wide ? 19 : std::getenv("HKV_LONG") ? 258 : 67;
    for (int i = 0; i < steps; ++i) {
        llama_batch_ext_clear(batch);
        const int count = i+1 == steps ? 1 : int(cp.n_ubatch);
        for (int j = 0; j < count; ++j) {
            const int idx = llama_batch_ext_add_token(batch, 0, rng()%256);
            if (idx < 0 || !llama_batch_ext_set_pos(batch, idx, &pos) ||
                !llama_batch_ext_set_output_logits(batch, idx, j+1 == count)) return 7;
            ++pos;
        }
        if (llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch)) return 4;
        const auto * logits = llama_get_logits_ith(ctx, -1);
        if (!logits) return 5;
        for (int j = 0; j < 256; ++j) {
            if (!std::isfinite(logits[j])) return 6;
            std::printf("%.9g\n", logits[j]);
        }
    }
    llama_batch_ext_free(batch);
    llama_free(ctx);
    llama_model_free(model);
    gguf_free(m);
    llama_backend_free();
}
