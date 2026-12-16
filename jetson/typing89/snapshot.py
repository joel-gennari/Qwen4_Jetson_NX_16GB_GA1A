"""Isolated text-only decision and edit trial. No model text is saved or executed."""
import json
from pathlib import Path
import re
import sys
import time
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

BRIEF = ('Create a small HTML image with one inline SVG. Only the complete SVG, no fences. '
         'Use a title with the exact scene, no other text. Use simple shapes, no scripts, '
         'at most 10 shapes total. Scene: A boy holding a ')
SCENES = ('light at night', 'light during the day', 'light blue balloon')
# If generation fails the contract, keep the diagnostic and measure an
# authored control separately. Never silently count this as a generated draft.
FIXTURE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 180">
<title>A boy holding a light</title>
<rect width="200" height="180" fill="#8fccee"/>
<circle cx="84" cy="53" r="20" fill="#ca8959"/>
<path d="M64 50 Q74 15 105 43 L96 46 Q74 42 64 50" fill="#322321"/>
<path d="M84 112 L68 161 M84 112 L104 161" stroke="#252850" stroke-width="13"/>
<path d="M64 75 H104 V119 H64Z" fill="#276cb6"/>
<path d="M67 82 L52 108 M102 82 L129 72" stroke="#ca8959" stroke-width="9"/>
<path d="M129 72 V50" stroke="#202839" stroke-width="6"/>
<circle cx="129" cy="44" r="13" fill="#ffdf5b"/>
</svg>"""
ASK = """The preceding answer is a private draft. The complete new request follows.
{}
Decide whether a small edit suffices. If not, reply REDRAW. Otherwise update the picture
and its title, keeping unaffected code exactly. Output only one or more edits like this.
<<<
exact unique old text
===
new text
>>>
Each old text must be copied literally from the original. Do not include fences."""


def change(source, proposal):
    """Every replacement must match once, in the original, with no overlap."""
    edits = []
    text = proposal.strip()
    while text and len(edits) < 12:
        block = re.match(r'<<<\n(.+?)\n===\n(.*?)\n>>>(?:\n|\Z)', text, re.S)
        if not block or source.count(block[1]) != 1:
            raise ValueError('Unbound edit')
        start = source.index(block[1])
        edits.append((start, start+len(block[1]), block[2]))
        text = text[block.end():].lstrip()
    if text or not edits:
        raise ValueError('Invalid edit list')
    result, end = source, len(source)
    for start, stop, replacement in sorted(edits, reverse=True):
        if stop > end:
            raise ValueError('Overlapping edits')
        result, end = result[:start]+replacement+result[stop:], start
    return result, len(source)-sum(b-a for a,b,_ in edits)


def drawing(source, scene):
    """Structural screen only. A changed shape does not prove a correct illustration."""
    blocks = re.findall(r'<svg\b.*?</svg>', source, re.S | re.I)
    if len(blocks) == 1:
        source = blocks[0]
    if len(source)>24000 or re.search(r'<!(?!--)|<\?', source):
        return None
    try:
        root = ET.fromstring(source.strip())
    except ET.ParseError:
        return None
    names = lambda node: node.tag.split('}')[-1]
    if names(root) != 'svg':
        return None
    titles = [' '.join(node.itertext()).strip().lower().rstrip('.') for node in root.iter()
              if names(node) == 'title']
    if titles != ['a boy holding a '+scene]:
        return None
    shapes = []
    for node in root.iter():
        tag = names(node)
        if tag in ('svg','g','title'):
            continue
        if tag not in ('rect','path','line','ellipse','circle','polygon','polyline'):
            return None
        shapes.append((tag, tuple(sorted(node.attrib.items()))))
    return shapes if 2 <= len(shapes) <= 10 else None


def generate(messages, *, warm=False):
    body = dict(model='qwen4', messages=messages, seed=1, temperature=0, presence_penalty=1.5,
                cache_prompt=not warm, max_tokens=1 if warm else 1200,
                chat_template_kwargs={'enable_thinking':False}, ga1a_live=True)
    req = Request('http://127.0.0.1:8094/v1/chat/completions',
                  data=json.dumps(body).encode(), headers={'Content-Type':'application/json'})
    start = time.monotonic()
    with urlopen(req, timeout=80) as response:
        result = json.load(response)
    elapsed = round(1000*(time.monotonic()-start))
    choice, = result['choices']
    return choice['message']['content'] or '', elapsed, choice['finish_reason']=='stop'


def run(editor):
    def prompt(scene):
        request = dict(messages=[dict(role='user', content=BRIEF+scene)])
        return editor.guided(request, False, direct=True)['messages']
    original = prompt('light')
    source, build, stop = generate(original)
    # A fenced answer or an HTML wrapper may contain one complete SVG.
    blocks = re.findall(r'<svg\b.*?</svg>', source, re.S | re.I)
    if len(blocks) == 1:
        source = blocks[0]
    base = drawing(source,'light')
    generated = bool(stop and base)
    if not generated:
        source = FIXTURE
        base = drawing(source, 'light')
        assert base
    previous = original+[dict(role='assistant', content=source)]
    for index, arm in enumerate('ABBAAB'):
        scene = SCENES[index//2]
        # Rebuild identical starting context, including the old answer, before either arm.
        generate(previous+[dict(role='user', content='Ready?')], warm=True)
        row = dict(index=index, arm=arm, scene=scene, build_ms=build, chars=len(source),
                   generated_source=generated,
                   decision_ms=0, saved=0, decision='direct')
        accepted = False
        if arm == 'B':
            reply, cost, complete = generate(previous+[dict(role='user',content=ASK.format(BRIEF+scene))])
            row.update(decision_ms=cost, decision='redraw' if reply.strip()=='REDRAW' else 'invalid')
            if complete and reply.strip() != 'REDRAW':
                try:
                    updated, kept = change(source,reply)
                    shapes = drawing(updated, scene)
                    if shapes and shapes != base and kept:
                        row.update(decision='edit', saved=kept)
                        accepted = True
                    else:
                        row.update(decision='failed_check')
                except ValueError:
                    pass
        cost = 0
        if not accepted:
            updated, cost, complete = generate(prompt(scene))
            shapes = drawing(updated, scene)
            accepted = bool(complete and shapes and shapes != base)
        row.update(ok=accepted, total_ms=row['decision_ms']+cost)
        print(json.dumps(row), flush=True)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent/'stageb/current'))
    from ga1a_os.headless import gateway_modules
    run(gateway_modules()[1])
