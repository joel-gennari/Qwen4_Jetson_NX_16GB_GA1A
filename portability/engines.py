"""Model settings and IO for upgrade comparisons. No scoring or workflow decisions."""
import hashlib
from http.client import HTTPConnection
import json
import time

from quality.loop51 import batch


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def identity(value):
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=True))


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


class Jetson:
    """The qualified hardware path. Reuse the guard and pinned runtime checks."""
    def __init__(self, config):
        if config != dict(adapter='jetson-boost', model='qwen4', revision='IQ1_M boost 2026-12-12',
                          thinking_tokens=512):
            raise ValueError('Use a separately qualified adapter for another Jetson profile')
        self.config = config

    def generate(self, root, tasks):
        return batch.run(root, tasks, self.config['thinking_tokens'])


class Loopback:
    """Separate, already running local chat server. Never follows redirects."""
    def __init__(self, config):
        if (set(config) != {'adapter', 'model', 'revision', 'port', 'settings'}
                or not all(isinstance(config[k], str) and config[k].strip() for k in ('model','revision'))
                or type(config['port']) is not int or not 1 <= config['port'] <= 65535
                or config['port'] in (8094, 18094)
                or not isinstance(config['settings'], dict)
                or not set(config['settings']) <= {'temperature', 'seed', 'max_tokens',
                                                   'reasoning_effort', 'top_p', 'max_completion_tokens'}
                or len(set(config['settings']) & {'max_tokens','max_completion_tokens'}) != 1):
            raise ValueError('Invalid local model configuration')
        self.config = config

    def request(self, prompt):
        body = dict(self.config['settings'], model=self.config['model'], stream=False,
                    messages=[dict(role='user', content=prompt)])
        conn = HTTPConnection('127.0.0.1', self.config['port'], timeout=600)
        try:
            conn.request('POST', '/v1/chat/completions', json.dumps(body), {'Content-Type':'application/json'})
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f'Local model returned {response.status}')
            data = json.loads(response.read(4*1024*1024))
        finally:
            conn.close()
        choice, = data['choices']
        text = choice['message']['content']
        finish = choice['finish_reason']
        # Never persist extra fields from the provider, including hidden reasoning.
        if (type(text) is not str or not text.strip() or finish not in ('stop','length')
                or '<think>' in text or '</think>' in text):
            raise ValueError('Expected a separate final answer channel')
        return text, finish, (data.get('usage') or {}).get('completion_tokens')

    def generate(self, root, tasks):
        root.mkdir(mode=0o700, exist_ok=True)
        rows, replies = [], []
        for i, task in enumerate(tasks):
            path = root/f'{i}.json'
            stamp = identity([self.config, task])
            if not path.exists():
                start = time.monotonic()
                text, finish, tokens = self.request(task['prompt'])
                row = dict(id=task['id'], prompt_sha256=digest(task['prompt']), answer_sha256=digest(text),
                           predicted_n=tokens, wall_s=round(time.monotonic()-start, 4), finish=finish)
                tmp = path.with_suffix('.partial')
                tmp.write_text(json.dumps(dict(stamp=stamp, row=row, answer=text)))
                tmp.replace(path)
            item = json.loads(path.read_text())
            if (item['stamp'] != stamp or digest(item['answer']) != item['row']['answer_sha256']
                    or item['row']['id'] != task['id'] or item['row']['prompt_sha256'] != digest(task['prompt'])):
                raise ValueError('Mismatched saved response')
            replies.append(item['answer'])
            rows.append(item['row'])
        return None, rows, replies


def engine(config):
    if config.get('adapter') == 'jetson-boost':
        return Jetson(config)
    if config.get('adapter') == 'loopback-chat':
        return Loopback(config)
    raise ValueError('Unknown adapter')
