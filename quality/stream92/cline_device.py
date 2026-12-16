"""One synthetic Cline completion over the installed Jetson gateway. No raw logs."""

from http.client import HTTPConnection
import json
from pathlib import Path
import re
import time
import sys


def check(info):
    from ga1a_os.smoke import call

    if info['model_port'] != 8094 or not Path.cwd().name.startswith('stream92-'):
        raise ValueError('Unexpected trial location')
    body = json.load(sys.stdin)
    if body.get('model') != 'qwen4-off' or body.get('stream') is not True or 'tools' in body:
        raise ValueError('Unexpected Cline request')
    conn = HTTPConnection('127.0.0.1', info['editor_port'], timeout=140)
    headers = {'Authorization': 'Bearer ' + info['api_key'], 'Content-Type': 'application/json'}
    data, events, stop, done = '', [], None, False
    try:
        conn.request('POST', '/ga1a/v1/chat/completions', json.dumps(body), headers)
        with conn.getresponse() as r:
            if r.status != 200:
                raise ValueError(f'HTTP {r.status}')
            for line in r:
                if line.strip() == b'data: [DONE]':
                    done = True
                    break
                if not line.startswith(b'data: '):
                    continue
                event = json.loads(line[6:])
                (choice,) = event['choices']
                delta = choice['delta']
                if set(delta) - {'role', 'content'} or stop:
                    raise ValueError('Unexpected delta')
                data += delta.get('content') or ''
                stop = choice.get('finish_reason')
                events.append(line)
    finally:
        conn.close()
    if (
        not done
        or stop != 'stop'
        or not re.fullmatch(
            r'\s*<attempt_completion>\s*<result>\s*COBALT92\s*</result>\s*</attempt_completion>\s*', data
        )
    ):
        raise ValueError('Expected only the synthetic completion. No response forwarded.')
    for _ in range(50):
        usage = json.loads(call(info['editor_port'], '/ga1a/v1/usage', 200, headers=headers))['requests'][0]
        if usage['status'] != 'running':
            break
        time.sleep(0.02)
    if usage['client'] != 'cline' or usage['id'] != event['id'] or usage['status'] != 'stop':
        raise ValueError('Unconfirmed Cline result')
    with open('cline-steps.json', 'x') as out:
        json.dump(
            [
                {
                    k: s.get(k)
                    for k in ('phase', 'prompt_tokens', 'cached_tokens', 'completion_tokens', 'elapsed_ms')
                }
                for s in usage['steps']
            ],
            out,
        )
    sys.stdout.buffer.write(b'\n'.join(events) + b'\ndata: [DONE]\n\n')


if __name__ == '__main__':
    if sys.argv[1:] == ['--package']:
        from package_check import temporary_gateway

        with temporary_gateway() as info:
            check(info)
    elif not sys.argv[1:]:
        sys.path.insert(0, str(Path.home() / '.local/share/ga1a-os/current'))
        from ga1a_os.headless import session, STATE

        check(session(STATE))
    else:
        sys.exit('Expected optional --package')
