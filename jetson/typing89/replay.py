"""Replay synthetic terminal edits against one idle local gateway. Never run or save HTML."""
from contextlib import redirect_stdout
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import sys
import time

CASES = [('kite', 'light', 100), ('light', 'kite', 350), ('kite', 'light', 750)]
ORDER = 'ABBAAB'
START = 'Create a small HTML image with one inline SVG of a boy holding a '
END = '. Give him a blue shirt. Use the object name as the SVG title. Return only compact HTML.'
CADENCE = (.093, .119, .079, .108, .127, .082, .103)
clock = time.monotonic


def inspect(html, expected, rejected):
    title = re.search(r'<title[^>]*>([^<]+)</title>', html, re.I)
    return dict(svg=bool(re.search(r'<svg\b.*</svg>', html, re.S | re.I)),
                title=bool(title and expected in title[1].lower()),
                current=bool(re.search(r'\b'+expected+r'\b', html, re.I)),
                stale=bool(re.search(r'\b'+rejected+r'\b', html, re.I)),
                blue=bool(re.search(r'blue|#[0-9a-f]{4}[c-f][0-9a-f]\b|#00f\b', html, re.I)),
                shapes=len(re.findall(r'<(?:path|circle|rect|ellipse|polygon|line)\b', html, re.I)),
                digest=sha256(html.encode()).hexdigest())


class Visible:
    def __init__(self, expected):
        self.expected = expected
        self.body = ''
        self.first = self.object_at = self.svg = None

    def write(self, chunk):
        if not self.body and chunk.strip() in ('GA1A', ''):
            return
        self.body += chunk
        if self.first is None:
            self.first = clock()
        if self.object_at is None and self.expected in self.body.lower():
            self.object_at = clock()
        if self.svg is None and '<svg' in self.body.lower():
            self.svg = clock()

    def isatty(self):
        return False

    def flush(self):
        pass


def replay(index, client, runtime, terminal):
    arm = ORDER[index]
    old, new, pause = CASES[index//2]
    class Counted(client.Preview):
        attempts = 0

        def fetch(self, *args):
            self.attempts += 1
            super().fetch(*args)

    p = Counted(runtime, [], direct=True)
    text = ''
    count = 0
    def type_keys(chars):
        nonlocal text, count
        for c in chars:
            time.sleep(.055 if c == '\b' else CADENCE[count % len(CADENCE)])
            text = text[:-1] if c == '\b' else text+c
            p.update(text)
            count += 1

    started = clock()
    try:
        type_keys(START+old)
        last = clock()
        while clock()-last < 12:
            state, lines = p.snapshot()
            before = ''.join(lines)
            if '<svg' in before.lower() and len(before) >= 220:
                break
            time.sleep(.015)
        else:
            raise RuntimeError('Original HTML did not begin')
        changed = clock()
        type_keys('\b'*len(old)+new+END)
        assert text == START+new+END
        time.sleep(pause/1000)
        state, lines = p.snapshot()
        visible = ''.join(lines)
        enter = clock()
        ticket = p.submit(text)
        output = Visible(new)
        history = []
        info = runtime.session(runtime.STATE)
        with redirect_stdout(output):
            terminal.answer(info, history, text, ticket=ticket, direct=True)
        done = clock()
        assert history[0]['content'] == text and len(history) == 2 and output.first
        html = history[-1]['content']
        assert output.body.rstrip() == html.rstrip()
        from ga1a_os.smoke import call
        records = json.loads(call(info['editor_port'], '/ga1a/v1/usage', 200,
                             headers={'Authorization':'Bearer '+info['api_key']}))['requests']
        step, = records[0]['steps']
        if step['status'] != 'stop':
            raise RuntimeError('Interrupted reply')
        def elapsed(t):
            return round((t-enter)*1000, 1) if t else None
        return dict(index=index, arm=arm, target=new, pause=pause, attempts=p.attempts,
                    original_ms=round((changed-last)*1000), typed_ms=round((enter-started)*1000),
                    original_chars=len(before), shared_chars=len(os.path.commonprefix([before,html])),
                    preview_chars=len(visible), reused=step.get('reused',False),
                    first_ms=elapsed(output.first), svg_ms=elapsed(output.svg),
                    object_ms=elapsed(output.object_at), done_ms=elapsed(done),
                    cached=step['cached_tokens'], prompt=step['prompt_tokens'],
                    generated=step['completion_tokens'], **inspect(html,new,old))
    finally:
        p.close()


if __name__ == '__main__':
    root = Path.home()/'.local/share/ga1a-os/current'
    sys.path.insert(0, str(root))
    from ga1a_os import headless, terminal, typing_preview
    index = int(sys.argv[1])
    if ORDER[index] == 'B':
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import candidate as typing_preview
    print(json.dumps(replay(index, typing_preview, headless, terminal)))
