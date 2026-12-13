"""Patch only the private, pinned single-slot server translation unit."""
if __package__:
    from quality.switch24 import build as base
else:
    import base

original_patch = base.patch

# This pinned revision declares t_max_prompt_ms but never reads or parses it.
# Use negative task-local values to transport the cap without changing task ABI.
PARSE = r'''
            if (data.contains("qwen4_prompt_batch")) {
                const auto & requested = data.at("qwen4_prompt_batch");
                if (params.n_parallel != 1 || params.n_batch != 1024 || params.n_ubatch != 1024 ||
                        type != SERVER_TASK_TYPE_COMPLETION || task.params.n_cmpl != 1 ||
                        task.tokens.n_media() != 0 || inputs.size() != 1) {
                    throw std::invalid_argument("qwen4_prompt_batch requires one text completion and single-slot 1024 batches");
                }
                int limit = 1024;
                if (requested == "auto") {
                    const int count = task.n_tokens();
                    if (count > 128 && count <= 512) {
                        limit = 128;
                    }
                } else if (requested.is_number_integer() &&
                           (requested == 128 || requested == 256 || requested == 512 || requested == 1024)) {
                    limit = requested.get<int>();
                } else {
                    throw std::invalid_argument("qwen4_prompt_batch must be auto or 128, 256, 512, 1024");
                }
                if (limit < 1024) {
                    task.params.t_max_prompt_ms = -limit;
                    task.params.cache_prompt = false;
                }
            }'''

RESULT = r'''        struct batch_result : server_task_result_cmpl_final {
            int limit, chunks, peak;
            json to_json() override {
                auto value = server_task_result_cmpl_final::to_json();
                auto & last = value.is_array() && !value.empty() ? value.back() : value;
                if (last.contains("timings")) {
                    auto & timing = last["timings"];
                    timing["qwen4_prompt_batch"] = limit;
                    timing["qwen4_prompt_chunks"] = chunks;
                    timing["qwen4_prompt_peak"] = peak;
                }
                return value;
            }
        };
        auto res = std::make_unique<batch_result>();
        res->limit = slot.qwen4_batch;
        res->chunks = slot.qwen4_chunks;
        res->peak = slot.qwen4_largest;'''


def patch(src):
    src = original_patch(src)

    def replace(old, new):
        nonlocal src
        if src.count(old) != 1:
            raise ValueError('Unexpected prefill anchor ' + old)
        src = src.replace(old, new)

    anchor = '            auto & types = task.params.speculative.types;'
    replace(anchor, anchor + PARSE)
    anchor = '        { "qwen4_depth_max", 4 },'
    replace(anchor, anchor + '''
        { "qwen4_prompt_batch_max", 1024 },
        { "qwen4_prompt_batch_auto_max", 512 },''')
    anchor = '    int qwen4_peak = 0;'
    replace(anchor, anchor + '''
    int qwen4_batch = 0, qwen4_largest = 0, qwen4_chunks = 0, qwen4_processed = 0;''')
    anchor = '        qwen4_peak = qwen4_rounds = 0;'
    replace(anchor, anchor + '''
        qwen4_batch = qwen4_largest = qwen4_chunks = qwen4_processed = 0;''')
    # Keep logical n_batch=1024 for the r6 checkpoint offset calculation.
    # Only the prompt filler and checkpoint tail see the smaller physical width.
    anchor = '                    // add prompt tokens for processing in the current batch'
    replace(anchor, '''                    const auto width = slot.task->params.t_max_prompt_ms;
                    slot.qwen4_batch = width < -1 ? (int) -width : n_ubatch;
                    const auto prompt_end = width < -1 ? std::min(n_batch, n_tokens_prev + slot.qwen4_batch) : n_batch;
''' + anchor)
    anchor = 'while (slot.prompt.n_tokens() < slot.task->n_tokens() && batch.size() < n_batch)'
    replace(anchor, anchor.replace('n_batch', 'prompt_end'))
    for anchor in ['const int tail = slot.task->n_tokens() > 2048 ? 128 : n_ubatch;',
                   'const bool near_prompt_end = slot.task->n_tokens() < slot.prompt.n_tokens() + n_ubatch;']:
        replace(anchor, anchor.replace('n_ubatch', 'slot.qwen4_batch'))
    anchor = '                    const auto n_tokens_cur = batch.size() - n_tokens_prev;'
    replace(anchor, anchor + '''
                    if (n_tokens_cur > 0) {
                        ++slot.qwen4_chunks;
                        slot.qwen4_largest = std::max(slot.qwen4_largest, (int) n_tokens_cur);
                        slot.qwen4_processed += n_tokens_cur;
                    }''')
    anchor = '                task->params.speculative.draft.n_max, qwen4_rounds, qwen4_peak, n_draft_total, (int) stats.n_draft_accepted);'
    replace(anchor, anchor + r'''
            SLT_INF(*this, "qwen4_prompt_batch=%d chunks=%d peak=%d processed=%d\n",
                qwen4_batch, qwen4_chunks, qwen4_largest, qwen4_processed);''')
    replace('        auto res = std::make_unique<server_task_result_cmpl_final>();', RESULT)
    return src


if __name__ == '__main__':
    base.patch = patch
    base.build()
