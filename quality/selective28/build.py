"""Extend the private Round 24 builder, never the installed r6 source."""
if __package__:
    from quality.switch24 import build as base
else:
    import base

original_patch = base.patch


def patch(src):
    src = original_patch(src)

    def replace(old, new):
        nonlocal src
        if src.count(old) != 1:
            raise ValueError('Unexpected phase anchor ' + old)
        src = src.replace(old, new)

    # Negative sentinels in the task-local cap preserve the uncapped width.
    replace('            cap = -1;', '''            cap = -1;
            if (data.contains("qwen4_phase")) {
                const auto & phase = data.at("qwen4_phase");
                if (data.contains("qwen4_depth") || (phase != "answer" && phase != "reasoning")) {
                    throw std::invalid_argument("Use one Direct phase or a depth");
                }
                cap = phase == "answer" ? -2 : -3;
            }''')
    replace('    int qwen4_peak = 0;', '''    int phase_end = 0, phase_closes = 0, phase_trim = 0;
    int before_rounds = 0, before_proposed = 0, before_accepted = 0;
    int qwen4_peak = 0;''')
    replace('        qwen4_peak = qwen4_rounds = 0;', '''        qwen4_peak = qwen4_rounds = 0;
        phase_end = phase_closes = phase_trim = 0;
        before_rounds = before_proposed = before_accepted = 0;''')
    replace('        if (cap >= 0) {', '''        if ((cap == -2 && phase_end) || (cap == -3 && !phase_end)) {
            return 0;
        }
        if (cap >= 0) {''')
    # The verifier samples a bonus token. End the candidate list BEFORE
    # </think> so even a wholly accepted draft cannot include an answer.
    replace('            slot.stats.n_draft_tokens += draft.size();', '''            if (slot.task->params.speculative.draft.n_max == -2) {
                const auto end = std::find(draft.begin(), draft.end(), 248069);
                slot.phase_trim += (int) (draft.end() - end);
                draft.erase(end, draft.end());
                if (!slot.spec_draft_q.empty()) {
                    slot.spec_draft_q.resize(draft.size());
                }
            }
            slot.stats.n_draft_tokens += draft.size();''')
    replace('        slot.generated.append(token_str, result.tok);', '''        if (result.tok == 248069 && ++slot.phase_closes == 1) {
            slot.phase_end = (int) slot.stats.n_gen;
            slot.before_rounds = slot.qwen4_rounds;
            slot.before_proposed = (int) slot.stats.n_draft_tokens;
            slot.before_accepted = (int) slot.stats.n_draft_accepted;
        }
        slot.generated.append(token_str, result.tok);''')
    # Original client validates effective cap and whole-request counters.
    replace('                task->params.speculative.draft.n_max, qwen4_rounds, qwen4_peak, n_draft_total, (int) stats.n_draft_accepted);',
            r'''                std::max(-1, (int) task->params.speculative.draft.n_max), qwen4_rounds, qwen4_peak, n_draft_total, (int) stats.n_draft_accepted);
            SLT_INF(*this, "phase_id=%d closes=%d boundary=%d trim=%d before=%d,%d,%d\n",
                (int) task->params.speculative.draft.n_max, phase_closes, phase_end, phase_trim,
                before_rounds, before_proposed, before_accepted);''')
    return src


if __name__ == '__main__':
    base.patch = patch
    base.build()
