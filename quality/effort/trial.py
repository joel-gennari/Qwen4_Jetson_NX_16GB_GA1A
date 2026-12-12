"""Synthetic development probes only. Run under the live guard on the Jetson."""
import argparse
import hashlib
import json
import re
import time
import urllib.request

BASE = 'http://127.0.0.1:8094/'
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
GRAMMAR = 'root ::= [ABC] [ABC] [ABC]'
INSTRUCTION = ('Choose one replacement for each numbered gap. Reply with exactly three '
               'uppercase letters A, B or C in gap order and nothing else.\n')
TASKS = {
    'py_tail': """Python. Return the last n entries of a list in original order.
Return a new empty list for n <= 0. Never alias the input, even for n >= len(xs).
def tail(xs, n):
    if [1]:
        return [2]
    return [3]
1 A n < 0 | B n <= 0 | C not xs
2 A [] | B xs | C None
3 A xs[n:] | B xs[-n] | C xs[-n:]""",
    'cpp_range': """C++17. Count elements in sorted vector<int> v in the inclusive
range [lo, hi]. Duplicates count. An inverted range is empty.
int count(const std::vector<int>& v, int lo, int hi) {
    if ([1]) return 0;
    auto start = std::[2](v.begin(), v.end(), lo);
    auto stop = std::[3](v.begin(), v.end(), hi);
    return int(stop - start);
}
1 A hi <= lo | B hi == lo | C hi < lo
2 A upper_bound | B lower_bound | C find
3 A upper_bound | B lower_bound | C find""",
    'js_lookup': """JavaScript. Return the first non-nullish value in a list of
objects for an own string key k. Keep zero, false and empty strings. Otherwise
return fallback. Objects may have a null prototype.
function lookup(items,k,fallback) {
  for (const obj of items) {
    if ([1] && [2]) return [3];
  }
  return fallback;
}
1 A Object.hasOwn(obj,k) | B k in obj | C obj.hasOwnProperty(k)
2 A obj[k] | B obj[k] !== null | C obj[k] != null
3 A k | B obj[k] | C obj[k] || fallback""",
}
KEY = {'py_tail': 'BAC', 'cpp_range': 'CBA', 'js_lookup': 'ACB'}


def payload(text, arm):
    enabled = arm not in ('off', 'off_grammar')
    body = dict(model='qwen4', messages=[dict(role='user', content=text)], stream=True,
                temperature=0, seed=1, cache_prompt=False, max_tokens=3072,
                chat_template_kwargs={'enable_thinking': enabled})
    if enabled:
        body['reasoning_budget_tokens'] = 1536
    if arm in ('high', 'low'):
        body['reasoning_effort'] = arm
    if arm == 'zero':
        body['presence_penalty'] = 0
    if arm.endswith('_grammar'):
        body['grammar'] = GRAMMAR
    return body


def request(path, data=None):
    req = urllib.request.Request(BASE + path, None if data is None else json.dumps(data).encode(),
                                 {'Content-Type': 'application/json'})
    return LOCAL.open(req, timeout=240)


def read(path, data=None):
    with request(path, data) as response:
        return json.load(response)


def probe():
    props = read('props')
    settings = props['default_generation_settings']
    penalty = settings['params']['presence_penalty']
    ids = {}
    for arm in ('off', 'full', 'high', 'low'):
        prompt = read('apply-template', payload('What is 4 + 5?', arm))['prompt']
        ids[arm] = read('tokenize', dict(content=prompt, add_special=False, parse_special=True))['tokens']
    distinct = len({tuple(tokens) for tokens in ids.values()}) == 3
    result = dict(presence_penalty=penalty, context=settings['n_ctx'],
                  counts={k: len(v) for k, v in ids.items()},
                  default_high=ids['full'] == ids['high'], distinct_controls=distinct,
                  low_differs=ids['low'] != ids['high'])
    print(json.dumps(result), flush=True)
    if not (penalty == 1.5 and settings['n_ctx'] == 32768 and distinct and result['default_high']):
        raise SystemExit('Unexpected runtime settings or control tokens')


def measure(stream, start, expected):
    observed = False
    answer = ''
    first = finish = timings = None
    for line in stream:
        if not line.startswith(b'data: '):
            continue
        if line.strip() == b'data: [DONE]':
            break
        event = json.loads(line[6:])
        if event.get('error'):
            raise RuntimeError('Server error')
        timings = event.get('timings') or timings
        for choice in event.get('choices', []):
            delta = choice.get('delta', {})
            if delta.get('reasoning_content') or delta.get('reasoning'):
                observed = True
            answer += delta.get('content') or ''
            if first is None and answer.strip():
                first = round(time.monotonic() - start, 3)
            finish = choice.get('finish_reason') or finish
    if not timings or finish not in ('length', 'stop'):
        raise RuntimeError('Incomplete response')
    wall = round(time.monotonic() - start, 3)
    valid = bool(re.fullmatch('[ABC]{3}', answer.strip()))
    patch = answer.strip() if valid and finish == 'stop' else None
    failed = None if patch is None else sum(a != b for a, b in zip(patch, expected))
    return dict(observed=observed, finish=finish, valid=valid, patch=patch,
                failed=failed, solved=patch == expected, first_s=first, wall_s=wall,
                generated=timings['predicted_n'], generation_ms=timings['predicted_ms'],
                prompt_tokens=timings['prompt_n'], cached=timings.get('cache_n'))


def schedule(phase):
    # Reverse each pair on every other task. Full and explicit High share token IDs.
    for i, name in enumerate(TASKS):
        arms = {'off': ['off', 'off_grammar'], 'penalty': ['full', 'zero'],
                'effort': ['high', 'low'], 'format': ['full', 'full_grammar']}[phase]
        for arm in (arms[::-1] if i % 2 else arms):
            yield name, arm


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['probe', 'off', 'penalty', 'effort', 'format'])
    phase = parser.parse_args().phase
    probe()
    if phase == 'probe':
        return
    for name, arm in schedule(phase):
        text = INSTRUCTION + TASKS[name]
        body = payload(text, arm)
        start = time.monotonic()
        with request('v1/chat/completions', body) as stream:
            result = measure(stream, start, KEY[name])
        print(json.dumps(dict(task=name, arm=arm, sha256=hashlib.sha256(text.encode()).hexdigest(),
                              **result)), flush=True)
        if arm == 'full_grammar' and (not result['observed'] or not result['valid']):
            raise SystemExit('Check reasoning and grammar compatibility')


if __name__ == '__main__':
    main()
