"""A disposable Claude Code read-only session for synthetic loopback tests on macOS."""
from pathlib import Path
import tempfile
import uuid

from chat.claude_client import PROFILE, endpoint, invoke, start


def run(base_url, task, followup, fixture, *, timeout=300, key='mock-local-only', allow=True):
    """Return final text in memory only. Never log this return object."""
    if not isinstance(key, str) or not key or any(ord(c)<33 or ord(c)>126 for c in key):
        raise ValueError('Expected an opaque, single-use test key.')
    if not (isinstance(fixture,str) and 0 < len(fixture.encode()) <= 16 * 1024):
        raise ValueError('Requires a small synthetic file.')
    with tempfile.TemporaryDirectory(prefix='client-', dir='/private/tmp') as work:
        command, env, project = start(Path(work), base_url, key)
        source = project/'fixture.txt'
        source.write_text(fixture)
        session = str(uuid.uuid4())
        report = dict(first='', resumed='', first_s=None, resumed_s=None)
        for label, prompt in [('first', task), ('resumed', followup)]:
            if not prompt:
                break
            result, stats = invoke(command,env,project,prompt,session,label=='resumed',timeout,allow)
            report[label] = result
            report[label+'_s'] = stats['seconds']
            report[label+'_stats'] = stats
            if stats['status'] != 'complete' or stats['denied']:
                break
        if list(project.iterdir()) != [source] or source.read_text() != fixture:
            raise RuntimeError('Project changed during the fixture')
        return report
