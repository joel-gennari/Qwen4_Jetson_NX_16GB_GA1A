"""Only the n-gram drafter sees old tokens. Qwen samples every accepted position."""
if __package__:
    from jetson.prefix88 import preview
else:
    import preview


def patch(source, *, prefix_only=False):
    text = preview.patch(source)

    def change(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError('Unexpected r88 source: '+old[:35])
        text = text.replace(old, new)

    change('    llama_tokens spec_prompt;', '''    llama_tokens spec_prompt;
    llama_tokens ga1a_previous;
    int ga1a_cap = 0;''')
    change('        generated_token_probs.clear();', '''        generated_token_probs.clear();
        ga1a_previous.clear();
        ga1a_cap = 0;''')
    change('task.params.control_text = "ga1a_live";', '''task.params.control_text = "ga1a_live";
                if (task.params.sampling.temp == 0 && data.contains("ga1a_candidate") &&
                        data.at("ga1a_candidate").is_string()) {
                    const auto proposed = data.at("ga1a_candidate").get<std::string>();
                    if (proposed.size() >= 64 && proposed.size() <= 4096) {
                        task.params.control_text += proposed;
                    }
                }''')
    change('slot.task->params.control_text == "ga1a_live"',
           'slot.task->params.control_text.compare(0, 9, "ga1a_live") == 0')
    anchor = '        slot.task = std::make_unique<const server_task>(std::move(task));'
    change(anchor, '''        if (task.type == SERVER_TASK_TYPE_COMPLETION && task.params.control_text.size() > 9 &&
                task.params.control_text.compare(0, 9, "ga1a_live") == 0) {
            slot.ga1a_previous = common_tokenize(ctx_tgt, task.params.control_text.substr(9), false, false);
            task.params.control_text.resize(9);
        }
''' + anchor)
    anchor = '                        const bool spec_reject = slot.use_spec_rejection();'
    change(anchor, '''                        slot.ga1a_cap = 0;
                        const auto & old = slot.ga1a_previous;
                        if (old.size() >= 20 && slot.stats.n_gen >= 8) {
                            const auto generated = slot.prompt.tokens.get_text_tokens();
                            if (generated.size() >= 7) {
                                llama_tokens key(generated.end()-7, generated.end());
                                key.push_back(slot.sampled);
                                // Offer only a consecutive match, never a splice through the prompt.
                                auto match = std::find_end(old.begin(), old.end(), key.begin(), key.end());
                                if (match != old.end() && old.end()-match >= 20) {
                                    slot.ga1a_cap = std::min<int>(24, old.end()-match-8);
                                    // The pinned ngram-simple search ignores position 0 and
                                    // requires a 58-token history. Padding precedes the match.
                                    slot.spec_prompt.assign(58, key.front());
                                    slot.spec_prompt.insert(slot.spec_prompt.end(), match, match+8+slot.ga1a_cap);
                                    slot.spec_prompt.insert(slot.spec_prompt.end(), key.begin(), key.end()-1);
                                }
                            }
                        }

''' + anchor)
    change('/* .n_max    = */ n_draft_max,',
           '/* .n_max    = */ slot.ga1a_cap ? std::min(n_draft_max, slot.ga1a_cap) : n_draft_max,')
    anchor = '                GGML_ASSERT(accepted.size() >= 1);'
    change(anchor, anchor + r'''
                if (slot.ga1a_cap && !slot.spec_is_replay && slot.spec_draft.size() > 4) {
                    SRV_INF("ga1a_verified offered=%zu kept=%zu\n", slot.spec_draft.size(), accepted.size()-1);
                }''')
    if prefix_only:
        # Skip ambiguous repeated blocks. Once the target diverges from
        # the source it can never qualify again for this request.
        change('if (old.size() >= 20 && slot.stats.n_gen >= 8) {',
               '''if (slot.stats.n_gen >= 16 && old.size() >= size_t(slot.stats.n_gen) + 12) {''')
        change('if (generated.size() >= 7) {', '''if (generated.size() >= size_t(slot.stats.n_gen-1) &&
                                    std::equal(old.begin(), old.begin()+slot.stats.n_gen-1,
                                               generated.end()-(slot.stats.n_gen-1)) &&
                                    old[slot.stats.n_gen-1] == slot.sampled) {''')
        change('auto match = std::find_end(old.begin(), old.end(), key.begin(), key.end());',
               'auto match = old.begin()+slot.stats.n_gen-8;')
    return text
