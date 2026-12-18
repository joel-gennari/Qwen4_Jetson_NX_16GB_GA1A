"""Restore original single-turn split boundaries only for the zero-penalty experiment."""
if __package__:
    from jetson.ista133 import router as previous
else:
    import previous


def patch(text):
    text = previous.patch(text)
    anchors = [
        ('bool do_checkpoint = !ista_short && params_base.n_ctx_checkpoints > 0;',
         '''const bool ista_repair = ista_short && slot.task->params.sampling.penalty_present == 0.0f;
                    bool do_checkpoint = (!ista_short || ista_repair) && params_base.n_ctx_checkpoints > 0;'''),
        # Original r6 uses min(batch,4+ubatch) and min(batch,4). For short
        # inputs the 128-token cap therefore gives offsets 128 and four.
        ('const int n_last = std::min(n_batch, offset);',
         'const int n_last = std::min(ista_fill, offset);'),
        # Split at the user boundary and both offsets, without saving unused
        # snapshots. The long path still saves its original checkpoints.
        ('if (do_checkpoint) {\n                        create_checkpoint(slot,',
         'if (do_checkpoint && !ista_short) {\n                        create_checkpoint(slot,'),
    ]
    for old, new in anchors:
        if text.count(old) != 1:
            raise ValueError('Unexpected r6 split rules')
        text = text.replace(old,new)
    return text


if __name__ == '__main__':
    previous.build(patch)
