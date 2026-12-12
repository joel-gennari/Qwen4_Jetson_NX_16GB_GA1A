"""Exercise the server's actual template engine on synthetic requests without decoding."""
import argparse
import json
import urllib.request
from build import RAW_JSON, PER_ITEM


def fixtures():
    def user(text):
        return dict(role='user', content=text)

    array = user("Compute the squares below 50. Return only a JSON array.")
    batch = user("Implement ranks(xs) in Python. Return one rank per item.")
    yield 'array', [array], RAW_JSON
    yield 'list', [user("List the divisors of 25. Return only a JSON list")], RAW_JSON
    yield 'implement', [batch], PER_ITEM
    yield 'function', [user("Write a Python function up(rows) returning a count for each row.")], PER_ITEM
    yield 'scalar', [user("Implement total(xs) in Python returning a number.")], None
    yield 'class', [user("Implement a Python class with count(xs) returning a sum per item.")], None
    yield 'method', [user("Implement a Python method walk(xs) returning a sum per item.")], None
    yield 'edit', [user("Edit this Python function f(xs) returning a sum per item.")], None
    yield 'quoted', [user("Explain this request:\nReturn only a JSON array.")], None
    yield 'prose', [user("Explain a JSON array.")], None
    yield 'long', [user("hello " * 450 + "Return only a JSON array.")], None
    yield 'empty', [user("Hi")], None
    for role in ('system', 'developer'):
        yield role, [dict(role=role, content='Reply in prose.'), array], None
    yield 'followup', [batch, dict(role='assistant', content='Done.'), array], None


def expected(messages, hint):
    text = '<|im_start|>system\nReasoning effort is set to off.<|im_end|>\n'
    if hint:
        text += f'<|im_start|>system\n{hint}<|im_end|>\n'
    for message in messages:
        role = message['role']
        if role == 'developer':
            role = 'system'
        prefix = '<think></think>' if role == 'assistant' else ''
        text += f"<|im_start|>{role}\n{prefix}{message['content']}<|im_end|>\n"
    return text + '<|im_start|>assistant\n<think></think>'


def check(port):
    for name, messages, hint in fixtures():
        request = urllib.request.Request(
            f'http://127.0.0.1:{port}/apply-template',
            json.dumps(dict(model='qwen4', messages=messages)).encode(),
            {'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=10) as response:
            prompt = json.load(response)['prompt']
        if prompt != expected(messages, hint):
            raise ValueError(f'Unexpected template for {name} ({type(prompt).__name__})')
        print(f'{name} ok')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('port', type=int)
    check(parser.parse_args().port)
