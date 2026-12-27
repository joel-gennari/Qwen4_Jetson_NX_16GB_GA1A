// One fresh sequence per process. Only a synthetic lookup, no project input.
#include "llama.h"
#include "ggml-backend.h"
#include "ggml-cpu.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <string>
#include <vector>

using Clock = std::chrono::steady_clock;
static double elapsed(Clock::time_point start) {
    return std::chrono::duration<double>(Clock::now()-start).count();
}

int main(int argc, char ** argv) {
    if (argc != 7) return 1;
    llama_backend_init();
    auto mp = llama_model_default_params();
    const char * paths[] = {argv[1], argv[2]};
    ggml_backend_dev_t devices[] = {ggml_backend_dev_by_name("CUDA0"), nullptr};
    if (!devices[0]) return 2;
    mp.devices = devices;
    mp.n_gpu_layers = 99;
    mp.lazy_mode = LLAMA_LAZY_MODE_ON;
    mp.load_mode = LLAMA_LOAD_MODE_MMAP;
    llama_model_tensor_buft_override overrides[] = {
        {"^blk[.](33|38|39)[.]ffn_(up|down|gate|gate_up)_exps[.]weight$", ggml_backend_cpu_buffer_type()},
        {nullptr, nullptr}
    };
    if (std::string(argv[3]) == "ista") mp.tensor_buft_overrides = overrides;
    auto * model = llama_model_load_from_splits(paths, 2, mp);
    if (!model) return 3;
    auto cp = llama_context_default_params();
    if (std::getenv("HKV_HYBRID")) cp.type_k = cp.type_v = GGML_TYPE_Q8_0;
    cp.n_ctx = std::stoi(argv[4]);
    const size_t chunk = std::stoul(argv[6]);
    if (chunk != 8 && chunk != 128) return 12;
    cp.n_batch = cp.n_ubatch = chunk;
    cp.n_threads = cp.n_threads_batch = 4;
    cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
    auto * ctx = llama_init_from_model(model, cp);
    if (!ctx) return 4;
    const auto * vocab = llama_model_get_vocab(model);
    const auto encode = [&](std::string text) {
        std::vector<llama_token> ids(text.size()+16);
        int n = llama_tokenize(vocab, text.data(), text.size(), ids.data(), ids.size(), false, true);
        if (n < 1) std::exit(5);
        ids.resize(n);
        return ids;
    };
    auto tokens = encode("<|im_start|>user\nRemember this inventory entry. The code for violet kestrel is 739162.\n");
    const auto filler = encode("The ledger records ordinary deliveries of oak and copper.\n");
    const auto end = encode("\nWhat is the code for violet kestrel? Reply with only the six digits.<|im_end|>\n<|im_start|>assistant\n<think></think>");
    const size_t length = std::stoul(argv[5]);
    if (length + 16 > cp.n_ctx || length < tokens.size()+end.size()) return 6;
    for (size_t i=0; tokens.size()+end.size() < length; ++i) tokens.push_back(filler[i%filler.size()]);
    if (std::getenv("HKV_LONG_RUN")) {
        for (int i=0; i<96; ++i) tokens.push_back(filler[i%filler.size()]);
    }
    tokens.insert(tokens.end(), end.begin(), end.end());
    auto * batch = llama_batch_ext_init(ctx);
    llama_pos pos = 0;
    auto process = [&](const llama_token * input, int n) {
        llama_batch_ext_clear(batch);
        for (int i=0; i<n; ++i, ++pos) {
            const int idx = llama_batch_ext_add_token(batch, 0, input[i]);
            if (idx < 0 || !llama_batch_ext_set_pos(batch, idx, &pos) ||
                !llama_batch_ext_set_output_logits(batch, idx, i == n-1)) std::exit(7);
        }
        if (llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch)) std::exit(8);
    };
    const bool stress = std::getenv("HKV_STRESS");
    const auto continuation = encode(" The next shipment lists four ceramic tiles and one folded map.\n");
    if (stress && length+96 > cp.n_ctx) return 13;
    auto start = Clock::now();
    for (size_t i=0; i<length; i+=chunk) {
        process(tokens.data()+i, std::min(chunk, length-i));
        if (pos % 8192 == 0) {
            llama_synchronize(ctx);
            std::fprintf(stderr, "prefill %d %.2f s\n", pos, elapsed(start));
        }
    }
    llama_synchronize(ctx);
    const double prefill = elapsed(start);
    start = Clock::now();
    double forced = 0;
    if (std::getenv("HKV_LONG_RUN")) {
        if (length+112 > cp.n_ctx || length <= end.size()+96) return 15;
        for (size_t i=length; i<length+96; ++i) {
            auto * scores = llama_get_logits_ith(ctx, -1);
            if (!scores || !std::all_of(scores, scores+llama_vocab_n_tokens(vocab),
                                        [](float x){ return std::isfinite(x); })) return 16;
            process(tokens.data()+i, 1);
        }
        llama_synchronize(ctx);
        forced = elapsed(start);
        start = Clock::now();
    }
    if (stress) {
        // Feed identical tokens to both arms. Compare predictions separately.
        std::vector<llama_token> predictions;
        const int n = llama_vocab_n_tokens(vocab);
        for (int j=0; j<96; ++j) {
            auto * scores = llama_get_logits_ith(ctx, -1);
            if (!scores || !std::all_of(scores, scores+n, [](float x){return std::isfinite(x);})) return 14;
            predictions.push_back(std::max_element(scores, scores+n)-scores);
            process(&continuation[j%continuation.size()], 1);
        }
        llama_synchronize(ctx);
        const double duration = elapsed(start);
        std::printf("{\"prefill_s\":%.5f,\"decode_s\":%.5f,\"tokens\":96,\"predictions\":[",
                    prefill, duration);
        for (size_t i=0; i<predictions.size(); ++i)
            std::printf("%s%d", i ? "," : "", predictions[i]);
        std::puts("]}");
        llama_batch_ext_free(batch);
        llama_free(ctx);
        llama_model_free(model);
        llama_backend_free();
        return 0;
    }
    std::string answer;
    int count = 0;
    for (; count<16; ++count) {
        auto * scores = llama_get_logits_ith(ctx, -1);
        if (!scores) return 9;
        const int n = llama_vocab_n_tokens(vocab);
        if (!std::all_of(scores, scores+n, [](float x){return std::isfinite(x);})) return 10;
        llama_token token = std::max_element(scores, scores+n)-scores;
        if (llama_vocab_is_eog(vocab, token)) break;
        char piece[512];
        int size = llama_token_to_piece(vocab, token, piece, sizeof piece, 0, false);
        if (size < 0) return 11;
        answer.append(piece, size);
        process(&token, 1);
    }
    llama_synchronize(ctx);
    const double decode = elapsed(start);
    auto first = answer.find_first_not_of(" \t\r\n");
    auto last = answer.find_last_not_of(" \t\r\n");
    bool hit = first != std::string::npos && answer.substr(first,last-first+1) == "739162";
    std::printf("{");
    if (std::getenv("HKV_LONG_RUN")) std::printf("\"forced_s\":%.5f,", forced);
    std::printf("\"prefill_s\":%.5f,\"decode_s\":%.5f,\"tokens\":%d,\"exact\":%s}\n",
                prefill, decode, count, hit ? "true" : "false");
    llama_batch_ext_free(batch);
    llama_free(ctx);
    llama_model_free(model);
    llama_backend_free();
}
