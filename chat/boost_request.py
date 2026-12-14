"""Model-specific transport for a single Full computation request."""

def boost_full(client, text):
    """One opt-in Full request on the existing loopback tunnel."""
    slot, = client.request('slots')
    if slot['is_processing'] is not False or slot['n_ctx'] != 32768:
        raise ValueError('Requires an idle 32K slot.')
    tokens = client.request('tokenize', dict(content=text, add_special=False))['tokens']
    if len(tokens) + 192 + 3072 > slot['n_ctx']:
        raise ValueError('Insufficient context.')
    body = dict(model='qwen4', qwen4_mode='coding', messages=[dict(role='user', content=text)],
                cache_prompt=False, temperature=0, seed=1, stream=True, max_tokens=3072,
                chat_template_kwargs=dict(enable_thinking=True), reasoning_budget_tokens=1536)
    return client.request('v1/chat/completions', body, client.read)
