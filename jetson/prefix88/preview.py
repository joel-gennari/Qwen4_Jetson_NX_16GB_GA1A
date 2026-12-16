"""An additional in-memory checkpoint for long, changing terminal drafts only."""
from pathlib import Path
import sys

if __package__:
    from jetson.prefix87 import trial
else:
    import trial


def patch(text):
    def replace_once(source, old, new):
        if source.count(old) != 1:
            raise ValueError('Requalify the pinned r6 source')
        return source.replace(old, new)
    anchor = '            task.apply_chat_session(chat_session);'
    # The pinned server only consumes control_text for CONTROL tasks. Use its
    # otherwise empty storage for an internal flag on COMPLETION tasks. No ABI
    # change, prompt edits, new task types or content retained.
    text = replace_once(text, anchor, anchor + '''
            if (task.type == SERVER_TASK_TYPE_COMPLETION && data.contains("ga1a_live") &&
                    data.at("ga1a_live") == true && task.params.n_cmpl == 1) {
                task.params.control_text = "ga1a_live";
            }''')
    anchor = '                    const auto last_user_pos = spans.last_user_message_pos();'
    text = replace_once(text, anchor, anchor + '''
                    const bool live_split = do_checkpoint && last_user_pos >= 0 &&
                        slot.task->n_tokens() <= 2048 && slot.task->n_tokens() - last_user_pos >= 192 &&
                        slot.task->params.control_text == "ga1a_live";''')
    # Keep both existing breaks. Do not split tiny continuation batches.
    return replace_once(text, trial.ANCHOR, '''if (live_split && slot.task->n_tokens() == slot.prompt.n_tokens() + 24 &&
                                    batch.size() >= n_tokens_prev + 64) {
                                SLT_DBG(slot, "%s", "GA1A preview checkpoint break\\n");
                                break;
                            }
                            '''+trial.ANCHOR)


if __name__ == '__main__':
    if Path.cwd()!=trial.ROOT or trial.OUT.parent!=trial.ROOT or not trial.OUT.name.startswith('prefix88-'):
        sys.exit('Use an isolated prefix88- directory under the runtime root')
    trial.build(patch)
