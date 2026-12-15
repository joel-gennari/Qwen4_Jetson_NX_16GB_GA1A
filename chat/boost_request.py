"""Model-specific transport for a single Full computation request."""

def boost_full(client, text, *, turn=None):
    """One opt-in Full request on the existing loopback tunnel."""
    slot, = client.request('slots')
    if slot['is_processing'] is not False or slot['n_ctx'] != 32768:
        if turn:
            turn.skipped('calculator', 'busy' if slot['is_processing'] else 'wrong_window', slot)
        raise ValueError('Requires an idle 32K slot.')
    body = dict(model='qwen4', qwen4_mode='coding', messages=[dict(role='user', content=text)],
                cache_prompt=False, temperature=0, seed=1, stream=True, max_tokens=3072,
                chat_template_kwargs=dict(enable_thinking=True), reasoning_budget_tokens=1536)
    if turn:
        return turn.infer('calculator', client, slot, body)
    tokens = client.request('tokenize', dict(content=text, add_special=False))['tokens']
    if len(tokens) + 192 + 3072 > slot['n_ctx']:
        raise ValueError('Insufficient context.')
    return client.request('v1/chat/completions', body, client.read)
