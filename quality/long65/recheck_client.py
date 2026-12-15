"""Re-evaluate the same handoff with the alternative system prompt."""
if __package__:
    from . import screen
else:
    import screen

base = screen.base
fingerprint = screen.fingerprint


def run(job, send):
    def review(mode, body):
        if mode == 'standard':
            if fingerprint(body) != job['standard']:
                raise ValueError('Review input changed')
            return
        result, finish = send('source', body)
        decision, note = screen.evaluator.decide(job['draft'], result, finish)
        if note is None:
            return
        messages = base.attach(base.single(note), job['fixed'])
        guided = [dict(role='system', content=job['reminder']), *messages]
        request = base.request(guided, 1536)
        if fingerprint(request) != job['solver']:
            if decision != 'replace':
                raise ValueError('Unexpected solver change')
            send('revised', request)

    screen.review(job, review)
