"""Patch only the private r6 prompt loop. Preserve its routing and prefix checks."""
if __package__:
    from jetson.prefix87 import trial as compiler
else:
    import compiler


def patch(text):
    def once(before, after):
        nonlocal text
        if text.count(before) != 1:
            raise ValueError('Recheck r6 prompt loop')
        text = text.replace(before, after)

    # The private workstation server is single-slot and text only. Restrict
    # scheduling to splittable generation tasks, never packed decisions.
    once('bool do_checkpoint = params_base.n_ctx_checkpoints > 0;', '''const bool ista_text = slot.task->type == SERVER_TASK_TYPE_COMPLETION &&
                        slot.can_split() && !input_tokens.has_mtmd;
                    const bool ista_short = ista_text && slot.task->n_tokens() <= 2048;
                    const int32_t ista_fill = ista_short ? std::min<int32_t>(128, n_batch) : n_batch;
                    bool do_checkpoint = !ista_short && params_base.n_ctx_checkpoints > 0;''')
    once('slot.task->n_tokens() && batch.size() < n_batch) {',
         'slot.task->n_tokens() && batch.size() < ista_fill) {')
    # Cover removal of the specialist footer in the next user turn. Keep
    # the final four-token split and the native restore validity checks.
    once('slot.task->n_tokens() > 2048 ? 128 : n_ubatch;',
         'slot.task->n_tokens() > 2048 ? (ista_text ? 252 : 128) : n_ubatch;')
    return text


def build(transform=patch):
    import subprocess
    compiler.build(transform)
    root = compiler.ROOT
    test = root/'router/test.cpp'
    compiler.verify(test,'9c92612db02a15d816c01b4fb43f1066d839234020c86e48cc92026ece286d84')
    lib = root/'llama.cpp/build/bin'
    binary = compiler.OUT/'candidate/route-test'
    subprocess.run(['g++','-std=c++17','-I'+str(root/'llama.cpp/common'),'-I'+str(root/'router/r6'),
                    test,'-L'+str(lib),'-Wl,-rpath,'+str(lib),'-lllama-common','-o',binary],check=True)
    if subprocess.check_output([binary],text=True).strip()!='33 routing tests passed':
        raise ValueError('Routing test mismatch')


if __name__ == '__main__':
    build()
