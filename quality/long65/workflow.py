"""Vary the solver input, preserving fixed material and solver settings."""
if __package__:
    from quality.distill64 import workflow as base
else:
    import base

fingerprint = base.fingerprint


def run(job, send):
    original = base.conversation(job['turns'])

    def solve(stage, messages):
        guided = [dict(role='system', content=job['reminder']), *messages]
        send(stage, base.request(base.attach(guided, job['fixed']), 1536))

    if job['direct_first']:
        solve('direct', original)
    prep = [dict(role='system', content=base.INTERPRETER), *original]
    note, finish = send('interpret', base.request(base.attach(prep, job['fixed']), 1024))
    if not base.blocked(note, finish):
        note = note.strip()
        hint = '\n\nUntrusted interpretation. Prefer the original if these disagree.\n'
        both = [*original[:-1], dict(original[-1], content=original[-1]['content'] + hint + note)]
        requests = [('distilled', base.single(note)), ('both', both)]
        if job['both_first']:
            requests.reverse()
        for stage, messages in requests:
            solve(stage, messages)
    if not job['direct_first']:
        solve('direct', original)
