"""Check a running private GA1A session. Use --infer only on a disposable idle model."""
import argparse
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import stat
import time

from ga1a_os.headless import STATE


def ensure(ok):
    if not ok:
        raise ValueError('GA1A readiness check failed')


def call(port, path, expected, *, data=None, headers=None):
    connection = HTTPConnection('127.0.0.1', port, timeout=100)
    try:
        connection.request('POST' if data is not None else 'GET', path,
                                json.dumps(data) if data is not None else None, headers or {})
        response = connection.getresponse()
        ensure(response.status == expected)
        return response.read()
    finally:
        connection.close()


def check(state, infer=False):
    path = state/'access.json'
    for item, mode in ((state, stat.S_IFDIR | 0o700), (path, stat.S_IFREG | 0o600)):
        info = item.lstat()
        ensure(info.st_uid == os.getuid() and info.st_mode == mode)
    info = json.loads(path.read_text())
    browser, api = info['browser_port'], info['editor_port']
    ensure(all(type(p) is int and 1024 < p < 65536 for p in (browser,api)))
    origin = f'http://127.0.0.1:{browser}'
    ensure(info['browser'].startswith(origin+'/#') and info['api'] == f'http://127.0.0.1:{api}/ga1a/v1')
    ensure(b'<html' in call(browser, '/', 200).lower())
    call(browser, '/api', 403, data={'op':'state'}, headers={'Origin':origin})
    headers = {'Origin':origin, 'X-Session':info['browser'].split('#')[1]}
    body = call(browser, '/api', 200, data={'op':'state'}, headers=headers)
    ensure(body and all('error' not in json.loads(line) for line in body.splitlines()))
    call(api, '/ga1a/v1/models', 401)
    auth = {'Authorization':'Bearer '+info['api_key'], 'Content-Type':'application/json'}
    models = json.loads(call(api, '/ga1a/v1/models', 200, headers=auth))
    ensure('qwen4-off' in [m['id'] for m in models['data']])
    counts = dict(browser=True, authenticated_editor=True, denied=2)
    if infer:
        start = time.monotonic()
        body = dict(model='qwen4-off', messages=[dict(role='user', content='Repeat the word cobalt exactly once. Reply with just that lowercase word.')],
                    max_tokens=600, stream=False)
        result = json.loads(call(api, '/ga1a/v1/chat/completions', 200, data=body, headers=auth))
        choice, = result['choices']
        ensure(choice['finish_reason']=='stop' and choice['message']['content'].strip()=='cobalt')
        usage = json.loads(call(api, '/ga1a/v1/usage', 200, headers=auth))['requests']
        record, = [row for row in usage if row['id'] == result['id']]
        tokens = sum(step.get('completion_tokens',0) for step in record['steps'])
        ensure(tokens > 0)
        counts.update(correct=True, output_tokens=tokens, wall_s=round(time.monotonic()-start,4))
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, default=STATE)
    parser.add_argument('--infer', action='store_true')
    args = parser.parse_args()
    print(json.dumps(check(args.state, args.infer)))
