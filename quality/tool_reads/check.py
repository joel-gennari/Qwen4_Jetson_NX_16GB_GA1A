"""Probe whether two independent XML reads can share a Cline reply, without a model."""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import tempfile
import threading
from unittest.mock import patch

from quality.cline55 import check as fixture


def probe(order, grouped):
    reads = tuple(fixture.READS[i] for i in order)
    replies = ('\n'.join(reads),) if grouped else reads
    replies += ('<attempt_completion><result>END_PROBE</result></attempt_completion>',)
    with tempfile.TemporaryDirectory(prefix='reads-', dir='/private/tmp') as root, \
            ThreadingHTTPServer(('127.0.0.1', 0), fixture.Peer) as server, \
            patch.object(fixture, 'REPLIES', replies):
        server.calls = []
        server.lock = threading.Lock()
        server.key = secrets.token_urlsafe(24)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            run, project, config = fixture.sandbox(
                Path(root), f'http://127.0.0.1:{server.server_port}', server.key)
            for name, text in fixture.FILES.items():
                (project / name).write_text(text)
            before = fixture.digest(project)
            events = run('--config', str(config), '--act', '--timeout', '35', '--json',
                         'Inspect labels.txt and defaults.txt. Only read files.')
            fixture.require(before == fixture.digest(project), 'Project changed')
            fixture.require(any(json.loads(line).get('text', '').strip() == 'END_PROBE'
                                for line in events.splitlines() if line.startswith('{')),
                            'Missing end marker')
        finally:
            server.shutdown()
    fixture.require(len(server.calls) == len(replies), 'Unexpected request count')
    markers = [text.splitlines()[0] for text in fixture.FILES.values()]
    trace = []
    for messages in server.calls:
        supplied = '\n'.join(fixture.plain(m) for m in messages if m['role'] == 'user')
        trace.append([i for i, marker in enumerate(markers) if marker in supplied])
    fixture.require(not trace[0], 'Marker leaked into first request')
    if not grouped:
        fixture.require(trace == [[], [order[0]], [0, 1]], 'Invalid serial control')
    return dict(order=order, grouped=grouped, markers_by_request=trace)


if __name__ == '__main__':
    print(json.dumps([probe(order, grouped) for order in [(0, 1), (1, 0)]
                      for grouped in [False, True]], indent=2))
