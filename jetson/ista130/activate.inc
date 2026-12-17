    // Switch after memory maintenance and before processing any microbatch.
    // The two schedulers share stream ordering but keep distinct allocation plans.
    draft_state130 * draft130 = nullptr;
    if (model.arch == LLM_ARCH_DFLASH && model.dflash_selector_hidden && cparams.ctx_other &&
            !graph_reuse_disable && !cparams.pipeline_parallel && cparams.n_seq_max == 1 &&
            !opt_ctx && !has_embd_row && !has_state_row && n_tokens_all == 5 &&
            batch_inp.tokens.size() == 5 && cparams.n_ubatch >= 5 &&
            std::all_of(batch_inp.tokens.begin(), batch_inp.tokens.end(), [](const auto & t) {
                return t.id != LLAMA_TOKEN_NULL && !t.has_embd && !t.has_state &&
                       t.embd_row < 0 && t.state_row < 0 && !t.output;
            })) {
        draft130 = &state130(this);
        if (!draft130->scheduler) {
            const size_t nodes = graph_max_nodes();
            for (auto & g : draft130->results) g = std::make_unique<llm_graph_result>(nodes);
            draft130->scheduler.reset(ggml_backend_sched_new(backend_ptrs.data(), backend_buft.data(),
                    backend_ptrs.size(), nodes, false, cparams.op_offload));
            if (!draft130->scheduler) return -2;
            ggml_backend_sched_set_copy_callback(draft130->scheduler.get(), sched_copy_experts, this);
            ggml_backend_sched_set_realloc_callback(draft130->scheduler.get(), sched_graph_realloc, this);
            std::fprintf(stderr, "ISTA130 scheduler\n");
        }
    }
    scoped130 scope130(draft130, sched, gf_res_prev, gf_res_prev_active);
