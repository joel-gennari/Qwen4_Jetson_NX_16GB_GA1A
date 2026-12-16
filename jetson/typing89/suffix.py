"""Change the meaning of a sentence while HTML is streaming. No browser or code execution."""
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
import json
import os
import re
import secrets
import sys
import time

if __package__:
    from . import replay
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import replay


LEAD = ('Create a tiny HTML image with an inline SVG. Use the scene as the SVG title. '
        'Keep it to eight shapes. Return only the HTML. Scene: A boy holding a ')
EDITS = [('light', ' at night.', 'at night', 100),
         ('light at night', '\b'*8+'during the day.', 'during the day', 350),
         ('light', ' blue balloon.', 'light blue balloon', 750)]


def check(html, phrase):
    title = re.search(r'<svg\b[^>]*>.*?<title\b[^>]*>([^<]+)</title>', html, re.S | re.I)
    actual = ' '.join(title[1].lower().split()).rstrip('.') if title else ''
    shapes = len(re.findall(r'<(?:path|circle|rect|ellipse|polygon|polyline|line)\b', html, re.I))
    return dict(title=actual.endswith(phrase) and 'boy' in actual and 'light' in actual,
                stale=any(term in actual and term not in phrase for term in ('night','day','balloon')),
                svg=bool(title and '</svg>' in html.lower()), shapes=shapes,
                script=bool(re.search(r'<script\b', html, re.I)))


FRESH = [
    ('Create a small HTML image with one inline SVG. Limit it to 8 shapes. Use the scene as the '
     'SVG title. Return only HTML. Scene: A girl carrying a ', 'backpack', ' in the rain.', 'in the rain', 100),
    ('Build an HTML page containing one tiny inline SVG. Use at most eight shapes. Set the SVG '
     'title to this whole scene: A red boat on a ', 'lake at dawn', '\b'*4+'dusk.', 'at dusk', 350),
    ('Create an HTML image of the following scene. Include one inline SVG with eight shapes at most. '
     'Use the whole scene for its SVG title. Scene: A small dog with a ', 'red', ' striped scarf.', 'red striped scarf', 750),
]


def run(index, client, terminal, runtime, *, fresh=False):
    lead, start, edit, phrase, pause = FRESH[index//2] if fresh else (LEAD, *EDITS[index//2])
    preview = client.Preview(runtime, [], direct=True)
    text = lead
    preview.update(text)

    def keys(chars):
        nonlocal text
        for i, c in enumerate(chars):
            time.sleep(.055 if c == '\b' else replay.CADENCE[i % len(replay.CADENCE)])
            text = text[:-1] if c == '\b' else text+c
            preview.update(text)

    try:
        keys(start)
        began = time.monotonic()
        while time.monotonic()-began < 12:
            state, lines = preview.snapshot()
            before = ''.join(lines)
            if '<svg' in before.lower() and len(before) >= 200:
                break
            time.sleep(.015)
        else:
            raise RuntimeError('Original HTML did not begin')
        changed = time.monotonic()
        keys(edit)
        assert text.endswith(phrase+'.')
        last = time.monotonic()
        time.sleep(pause/1000)
        enter = time.monotonic()
        ticket = preview.submit(text)
        output = replay.Visible(phrase)
        history = []
        with redirect_stdout(output):
            terminal.answer(runtime.session(None), history, text, ticket=ticket, direct=True)
        done = time.monotonic()
        assert history[0]['content'] == text and len(history) == 2 and output.first
        html = history[1]['content']
        assert output.body.rstrip() == html.rstrip()
        step, = runtime.engine.usage.recent()[0]['steps']
        if step['status'] != 'stop':
            raise RuntimeError('Unexpected stop')
        def ms(t):
            return round((t-enter)*1000, 1) if t else None
        checks = check(html,phrase)
        if fresh:
            scene = text.split(': ')[-1].rstrip('.').lower()
            title = re.search(r'<svg\b[^>]*>.*?<title\b[^>]*>([^<]+)</title>', html, re.S | re.I)
            checks['title'] = bool(title and ' '.join(title[1].split()).lower().rstrip('.') == scene)
            checks['stale'] = 'dawn' in html.lower() if 'dusk' in phrase else False
        return dict(index=index, arm=replay.ORDER[index], target=phrase, pause=pause,
                    original_ms=round((changed-began)*1000), edit_ms=round((last-changed)*1000),
                    original_chars=len(before), shared_chars=len(os.path.commonprefix([before,html])),
                    reused=step.get('reused',False), first_ms=ms(output.first), svg_ms=ms(output.svg),
                    object_ms=ms(output.object_at), done_ms=ms(done), cached=step['cached_tokens'],
                    prompt=step['prompt_tokens'], generated=step['completion_tokens'], **checks)
    finally:
        preview.close()


if __name__ == '__main__':
    index = int(sys.argv[1])
    base = Path(__file__).resolve().parent
    installed = Path.home()/'.local/share/ga1a-os/current'
    variant = sys.argv[2] if len(sys.argv)>2 else 'first'
    stage = 'stage' if variant == 'first' else 'stageb'
    sys.path.insert(0, str(installed if replay.ORDER[index]=='A' else base/stage/'current'))
    from ga1a_os import headless, live, terminal
    import candidate
    _, editor = headless.gateway_modules()
    key = secrets.token_urlsafe(32)
    with editor.serve(key, model_port=8094, idle=False) as api:
        api.engine.live = live.Live(editor, api.engine)
        info = dict(editor_port=api.server_port, api_key=key, model_port=8094)
        runtime = SimpleNamespace(STATE=None, session=lambda _:info, engine=api.engine)
        print(json.dumps(run(index, candidate, terminal, runtime, fresh=variant=='fresh')))
