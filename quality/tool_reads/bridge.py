"""Real Cline CLI against the editor bridge, with local handwritten model replies."""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sys
import tempfile
import threading

from quality.cline55 import check as fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'chat'))
import editor
from test_request_usage import Provider


def check():
    with tempfile.TemporaryDirectory(prefix='pair-', dir='/private/tmp') as root, \
            ThreadingHTTPServer(('127.0.0.1', 0), Provider) as model:
        model.requests, model.measured = [], []
        model.capacity, model.count = 32768, lambda _: 12000
        model.stops, model.metrics = {}, {}
        model.replies = {768: 'Task: Inspect two files\nPlan: Compare\nAsk: NONE',
                         3072: '<attempt_completion><result>END_PAIR</result></attempt_completion>'}
        threading.Thread(target=model.serve_forever, daemon=True).start()
        try:
            key = secrets.token_urlsafe(24)
            with editor.serve(key, model_port=model.server_port, idle=False) as api:
                url = f'http://127.0.0.1:{api.server_port}'
                run, project, config = fixture.sandbox(Path(root), url, key)
                run('auth', '--config', str(config), '-p', 'openai', '-b', url+editor.BASE,
                    '-k', key, '-m', 'qwen4')
                for name, text in fixture.FILES.items():
                    (project / name).write_text(text)
                before = fixture.digest(project)
                events = run('--config', str(config), '--act', '--timeout', '35', '--json',
                             '/read-pair labels.txt defaults.txt Compare the group and format.')
                fixture.require(before == fixture.digest(project), 'Project changed')
                fixture.require(any(json.loads(line).get('text', '').strip() == 'END_PAIR'
                                    for line in events.splitlines() if line.startswith('{')),
                                'Missing completion')
                rows = api.engine.usage.recent()
                fixture.require([r['status'] for r in rows] == ['stop','tool_requested'],
                                'Unexpected client activity')
                fixture.require(len(model.requests)==1 and
                                [r['reasoning_budget_tokens'] for r in model.requests]==[512],
                                'Expected one answer')
                messages = model.requests[0]['messages']
                first, last = editor.text(messages[1]), editor.text(messages[-1])
                fixture.require('/read-pair' in first, 'Original command missing')
                for text in fixture.FILES.values():
                    marker = text.splitlines()[0]
                    fixture.require(marker not in first and marker in last, 'Missing read result')
                print('Two read results in one tool follow-up. One model call. Files unchanged.')
        finally:
            model.shutdown()


if __name__ == '__main__':
    check()
