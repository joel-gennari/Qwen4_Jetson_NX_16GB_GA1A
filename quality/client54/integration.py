"""Test actual GA1A endpoints on disposable loopback ports under the Jetson guard."""
import http.client
import json
from pathlib import Path
import secrets
import sys
import time


def ga1a(root, data):
    sys.path.insert(0,str(root/'chat'))
    import editor
    key = secrets.token_urlsafe(32)
    calls = []
    with editor.serve(key,idle=False) as api:
        original = api.engine.post
        def measured(path, body):
            if path==editor.PATH:
                calls.append(body.get('reasoning_budget_tokens',0))
            return original(path,body)
        api.engine.post = measured
        def post(path, body):
            connection = http.client.HTTPConnection('127.0.0.1',api.server_port,timeout=300)
            try:
                connection.request('POST',editor.BASE+path,json.dumps(body),{'Authorization':'Bearer '+key})
                response = connection.getresponse()
                if response.status!=200:
                    return dict(status=response.status)
                if 'text/event-stream' not in response.getheader('Content-Type',''):
                    return json.load(response)
                events = []
                for line in response:
                    if not line.startswith(b'data: ') or line.strip()==b'data: [DONE]':
                        continue
                    event = json.loads(line[6:])
                    if event.get('error'):
                        return dict(status=502)
                    for choice in event['choices']:
                        if choice['delta'].get('content'):
                            events.append(dict(text=choice['delta']['content']))
                        if choice.get('finish_reason'):
                            events.append(dict(stop=choice['finish_reason']))
                return dict(status=200,events=events,thought=False)
            finally:
                connection.close()
        if data.get('check'):
            def question(text):
                return dict(model='qwen4',stream=True,messages=[dict(role='user',content=text)])
            report = {}
            report['messages_status'] = post('/messages',{})['status']
            for label, text in [('normal','Find the shortest path.'),('overflow',' xy'*33000)]:
                report[label] = post('/chat/completions/input_tokens',question(text))
            large = question('<task>Review the selected text.</task>'+' xy'*33000)
            report['cline_oversize_status'] = post('/chat/completions',large)['status']
            if calls or report['cline_oversize_status'] != 413:
                raise ValueError('Expected rejection before generation')
            prompt = '<task>/calculate Calculate 15 times 3/4 plus 5/8. Give a reduced fraction.</task>'
            result = post('/chat/completions',question(prompt))
            content = ''.join(r.get('text','') for r in result.get('events', []))
            record = json.loads(content.split('<result>')[1].split('</result>')[0])
            report.update(calculation=record['result']=='95/8',thinking=record['thinking'],
                          operation=record['operation']['op'])
            return dict(status=200,data=report)
        started = time.monotonic()
        response = post('/chat/completions', data)
        response.update(budgets=calls,seconds=round(time.monotonic()-started,3))
        return response
