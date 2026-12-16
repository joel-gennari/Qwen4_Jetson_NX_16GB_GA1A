"""Run from trusted client source over owner SSH. No workspace or local credentials."""
from contextlib import redirect_stdout
from http.client import HTTPException
from io import StringIO
import json
import os
from pathlib import Path
import select
import sys


def messages():
    """Poll between frames so drafts can stream without further keystrokes."""
    buf = b''
    while True:
        if not select.select([0], [], [], .024)[0]:
            yield None
            continue
        chunk = os.read(0, 65536)
        if not chunk:
            return
        rows = (buf + chunk).split(b'\n')
        buf = rows.pop()
        if len(buf) > 2**21:
            raise ValueError('Input too long')
        for row in rows:
            yield json.loads(row)


def send(kind, value):
    print(json.dumps([kind, value]), file=sys.__stdout__, flush=True)


class Stream:
    def write(self, text):
        if text:
            send('text', text)
        return len(text)

    def flush(self):
        pass

    def isatty(self):
        return False


def run(events, runtime, terminal, typing_preview, notices):
    history = []
    preview = pending = last = None
    revision = 0
    try:
        for event in events:
            if event is None:
                if preview:
                    frame = preview.snapshot()
                    if frame != last:
                        send('frame', [revision, *frame])
                        last = frame
                continue
            op, data = event
            if op == 'draft':
                revision, text, direct, thinking = data
                if preview is None:
                    preview = typing_preview.Preview(runtime, history, direct=direct, thinking=thinking)
                if preview.thinking != thinking:
                    preview.thinking = thinking
                    preview.update(text, switched=True)
                else:
                    preview.update(text)
                last = None
                continue
            if op == 'cancel':
                if preview:
                    preview.close()
                    preview = None
                continue
            try:
                with redirect_stdout(Stream()):
                    if op == 'chat':
                        text, direct, thinking = data[:3]
                        mode = pending or thinking
                        local = preview.local_answer(text) if preview else None
                        if local is not None:
                            print('  GA1A  ' + local)
                            history.extend([dict(role='user', content=text), dict(role='assistant', content=local)])
                        else:
                            ticket = preview.submit(text) if preview and preview.thinking == mode else None
                            terminal.answer(runtime.session(runtime.STATE), history, text,
                                            ticket=ticket, direct=direct, thinking=mode)
                        answer = history[-1]['content']
                        pending = mode if answer.startswith('GA1A decision ') else None
                        if len(data) == 4 and pending is None:
                            # Keep the actual question, without repeating one-turn
                            # instructions. A pending decision needs the exact input.
                            history[-2] = dict(role='user', content=data[3])
                        send('page', terminal.html_page(answer) if pending is None else None)
                    elif op == 'project' and pending is None:
                        # Never mix approved excerpts into subsequent live drafts.
                        prompt, thinking = data
                        with redirect_stdout(StringIO()) as output:
                            terminal.answer(runtime.session(runtime.STATE), [], prompt, plain=True,
                                            direct=True, thinking=thinking)
                        send('result', output.getvalue().strip())
                    elif op == 'status':
                        terminal.status(runtime, data)
                        notices.show()
                    elif op == 'new':
                        history.clear()
                        pending = None
                    elif op == 'guide':
                        if data in ('/help', '/about'):
                            terminal.guide(data, desktop=True)
                        elif not notices.handle(data):
                            print('  ' + terminal.HELP)
                    else:
                        raise ValueError('Invalid request')
            except terminal.Unavailable as exc:
                send('error', str(exc))
            except (OSError, HTTPException, ValueError, KeyError, TypeError):
                send('error', 'Gateway unavailable. Try /status.')
            finally:
                if preview:
                    preview.close()
                    preview = None
                send('done', pending)
    finally:
        if preview:
            preview.close()


if __name__ == '__main__':
    from ga1a_os import headless, terminal, typing_preview, updates
    send('ready', (Path.home()/'.config/ga1a/live-typing').is_file())
    run(messages(), headless, terminal, typing_preview, updates.Notices())
