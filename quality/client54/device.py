"""One request under the live guard. No host headers or credentials. Keep private."""
import json
from pathlib import Path
import sys
import time
import urllib.error

import transport


def exchange(path, payload):
    if path not in ('v1/messages', 'v1/messages/count_tokens', 'v1/chat/completions',
                    'v1/chat/completions/count_tokens', 'v1/chat/completions/input_tokens', 'tokenize', 'apply-template'):
        raise ValueError('Unapproved endpoint')
    started = time.monotonic()
    try:
        stream = transport.request(path, payload)
    except urllib.error.HTTPError as error:
        return dict(status=error.code)
    with stream:
        if not payload.get('stream') or path in ('apply-template', 'tokenize') or path.endswith(('input_tokens','count_tokens')):
            return dict(status=stream.status, data=json.load(stream))
        events = []
        thought = False
        usage = {}
        for line in stream:
            if not line.startswith(b'data: ') or line.strip() == b'data: [DONE]':
                continue
            event = json.loads(line[6:])
            if 'error' in event:
                raise ValueError('Stream error')
            if path == 'v1/messages':
                block = event.get('content_block', {})
                delta = event.get('delta', {})
                if block.get('type') == 'thinking' or delta.get('type') == 'thinking_delta':
                    thought = True
                # Only retain text or tool selectors. Rebuild the stream in the lab.
                usage.update(event.get('message', {}).get('usage', {}))
                usage.update(event.get('usage', {}))
                if block.get('type') == 'tool_use':
                    events.append(dict(tool=block['name'], args=block.get('input', {})))
                if 'partial_json' in delta:
                    events.append(dict(part=delta['partial_json']))
                if 'text' in delta:
                    events.append(dict(text=delta['text']))
                if delta.get('stop_reason'):
                    events.append(dict(stop=delta['stop_reason']))
            else:
                timing = event.get('timings', {})
                if timing:
                    usage.update(input_tokens=timing['prompt_n']+timing['cache_n'],
                                 output_tokens=timing['predicted_n'])
                for choice in event.get('choices', []):
                    delta = choice.get('delta', {})
                    if delta.get('reasoning') or delta.get('reasoning_content'):
                        thought = True
                    if delta.get('content'):
                        events.append(dict(text=delta['content']))
                    if choice.get('finish_reason'):
                        events.append(dict(stop=choice['finish_reason']))
        if any('<think>' in e.get('text','') for e in events):
            raise ValueError('Unsplit response')
        return dict(status=stream.status, events=events, thought=thought, usage=usage,
                    seconds=round(time.monotonic()-started,3))


if __name__ == '__main__':
    root = Path(sys.argv[1])
    route, body = json.loads((root/'input.private').read_text())
    transport.idle()
    if route=='native-check':
        import claude_protocol as peer
        started = time.monotonic()
        allowed = Path(body.pop('fixture'))
        result, n = peer.visible(peer.Loopback()(peer.MESSAGES, body), allowed)
        value = dict(status=200, result=result, usage=dict(output_tokens=n),
                     seconds=round(time.monotonic()-started,3))
    elif route=='ga1a':
        from integration import ga1a
        value = ga1a(root,body)
    else:
        value = exchange(route, body)
    (root/'output.private').write_text(json.dumps(value))
    print(json.dumps(dict(status=value['status'])), flush=True)
