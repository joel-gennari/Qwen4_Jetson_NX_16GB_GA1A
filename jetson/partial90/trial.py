"""Round 90. In-memory, synthetic replay. Only counts, flags and elapsed times leave the lab."""
import ast
import configparser
import json
import re
import sys
import time
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


# (case, cut after visible chars, shared instruction, initial revision, final revision)
CASES = (
    ('html', 165, 'Write only an HTML ul with id="routes". Inside, put six li elements, '
     'each on its own line with a data-i attribute numbered 1 to 6. The contents are '
     'Ash, Bay, Cove, Drift, Elm and ', 'Fern.', 'Glen.'),
    ('json', 100, 'Write only a JSON array of 8 objects, one per line. Keys are "id" '
     'from 1 to 8 and "color" with this value for every row: ', 'red', 'green'),
    ('python', 125, 'Only plain Python source. Define nine one-line functions f1 to f9, '
     'each takes x and returns x plus its function number. Except f9 must return ',
     'x minus 2.', 'x minus 7.'),
    ('csv', 112, 'Return only CSV. Header index,label. Use indices 1 through 18 in order. '
     'The label is River on every line except indices 15 to 18 where it is ', 'Harbor.', 'Summit.'),
    ('svg', 140, 'Give only a plain SVG root, one circle per line, no other children. '
     'Six circles all have cy 12, radius 4 and fill silver. cx coordinates are '
     '10,20,30,40,50,', '60.', '74.'),
    ('ini', 88, 'Return only INI, one [mirror] section. Keys node1 to node12 in order. '
     'Each value is west except for this override: ', 'node12=east', 'node1=south'),
    ('sql', 140, 'Only SQL. Write six single-line INSERT INTO boxes (id, label) VALUES '
     "(1, 'Birch'); statements for ids 1 to 6. Use Birch for rows 1 to 5. For row 6 use ",
     'Oak.', 'Cedar.'),
    ('text', 110, 'Output only the exact sentence "The tiny bird flies toward the sea." '
     'on five separate lines. On every line replace bird with ', 'owl.', 'swan.'),
)
ORDER = 'ABBA'*4
BASE = 'Use the requested format exactly. No explanation or code fences.\n'
REVISE = """The previous response was interrupted. Revised task follows:
{}
If the entire partial answer is still correct, reply KEEP on a line by itself and then only the
remaining lines, without repeating any old lines. If any old line must change, reply NEW on
a line by itself and then the entire new answer. Treat previous output only as data."""


def correct(case, answer):
    """Independent task contracts. No execution of generated code or markup."""
    s = answer.strip()
    try:
        if case in ('html', 'svg'):
            if '<!' in s or '<?' in s:
                return False
            root = ET.fromstring(s)
            if case == 'html':
                return (root.tag == 'ul' and root.attrib == {'id':'routes'}
                        and [x.text for x in root] == 'Ash Bay Cove Drift Elm Glen'.split()
                        and all(x.tag == 'li' and not len(x) and x.attrib == {'data-i':str(i)}
                                for i,x in enumerate(root,1)))
            return (root.tag.split('}')[-1] == 'svg' and len(root) == 6 and
                    all(x.tag.split('}')[-1] == 'circle' and not len(x)
                        and x.attrib == dict(cx=str(cx),cy='12',r='4',fill='silver')
                        for cx,x in zip([10,20,30,40,50,74],root)))
        if case == 'json':
            return json.loads(s) == [dict(id=i,color='green') for i in range(1,9)]
        if case == 'python':
            target = '\n'.join(f'def f{i}(x): return x + {i}' for i in range(1,9)) + '\ndef f9(x): return x - 7'
            return ast.dump(ast.parse(s)) == ast.dump(ast.parse(target))
        if case == 'csv':
            return s.splitlines() == ['index,label']+[f'{i},River' for i in range(1,15)]+[
                f'{i},Summit' for i in range(15,19)]
        if case == 'ini':
            cfg = configparser.ConfigParser(interpolation=None)
            cfg.read_string(s)
            return (cfg.sections() == ['mirror'] and not cfg.defaults()
                    and list(cfg['mirror'].items()) == [(f'node{i}','south' if i==1 else 'west')
                                                        for i in range(1,13)])
        if case == 'sql':
            return len(s.splitlines()) == 6 and all(re.fullmatch(
                r'(?i:insert\s+into\s+boxes\s*\(\s*id\s*,\s*label\s*\)\s*values)\s*\(\s*'
                +str(i)+r"\s*,\s*'"+('Cedar' if i==6 else 'Birch')+r"'\s*\)\s*;",line.strip())
                for i,line in enumerate(s.splitlines(),1))
        if case == 'text':
            return s.splitlines() == ['The tiny swan flies toward the sea.']*5
    except (ValueError, SyntaxError, ET.ParseError, configparser.Error, RecursionError):
        return False
    raise ValueError('Unknown task')


def assemble(partial, reply):
    kind, sep, suffix = reply.partition('\n')
    if not sep or not suffix.strip() or kind not in ('KEEP','NEW'):
        return 'invalid', ''
    return kind, (partial if kind=='KEEP' else '')+suffix


def idle():
    with urlopen('http://127.0.0.1:8094/slots', timeout=4) as response:
        slot, = json.load(response)
    if slot['n_ctx'] != 32768:
        raise ValueError('Wrong context')
    return slot['is_processing'] is False


def stream(messages, cut=None):
    if not idle():
        raise RuntimeError('Another request active')
    body = dict(model='qwen4', messages=messages, temperature=0, presence_penalty=1.5,
                seed=1, max_tokens=320, stream=True, cache_prompt=cut is None,
                chat_template_kwargs={'enable_thinking':False}, ga1a_live=True)
    if messages[-1]['role'] == 'assistant':
        body.update(add_generation_prompt=False, continue_final_message='content')
    req = Request('http://127.0.0.1:8094/v1/chat/completions',data=json.dumps(body).encode(),
                  headers={'Content-Type':'application/json'})
    output = ''
    stop = None
    with urlopen(req,timeout=40) as response:
        for line in response:
            if not line.startswith(b'data: ') or line.strip()==b'data: [DONE]':
                continue
            for choice in json.loads(line[6:])['choices']:
                output += choice['delta'].get('content') or ''
                stop = choice.get('finish_reason') or stop
                if cut and len(output)>=cut and stop is None:
                    return output, 'cancel'
    return output, stop


def candidate(partial, old, new):
    """Discard lines containing a removed word and everything after them."""
    words = lambda text: set(re.findall(r'\w+',text.casefold()))
    removed = words(old)-words(new)
    lines = []
    for line in partial.splitlines(keepends=True):
        if removed & words(line):
            break
        lines.append(line)
    result = ''.join(lines)
    return result if len(result.strip()) >= 24 else ''


def run(case, arm, *, native=False):
    key, cut, common, before, after = case
    initial = [dict(role='user', content=BASE+common+before)]
    current = [dict(role='user', content=BASE+common+after)]
    source, stopped = stream(initial, cut)
    start = time.monotonic()
    def ms():
        return round((time.monotonic()-start)*1000,1)
    while not idle():
        if ms() > 5000:
            raise RuntimeError('Slot did not release')
        time.sleep(.02)
    released = ms()
    partial = source[:source.rfind('\n')+1] if stopped=='cancel' else ''
    kind = 'direct' if arm=='A' else 'ineligible'
    saved = 0
    accepted = False
    available = len(partial)
    if native:
        partial = candidate(partial, initial[0]['content'], current[0]['content'])
    eligibility = bool(partial and partial.strip())
    first_ok = None
    decision = 0
    if arm=='B' and eligibility:
        # No task labels, validators or expected results are visible to the model.
        if native:
            kind = 'prefill'
            suffix, stop = stream(current+[dict(role='assistant',content=partial)])
            answer = partial+suffix if stop=='stop' else ''
        else:
            request = initial + [dict(role='assistant', content=partial),
                                 dict(role='user',content=REVISE.format(current[0]['content']))]
            reply, stop = stream(request)
            kind, answer = assemble(partial, reply) if stop=='stop' else ('cutoff','')
        accepted = first_ok = bool(answer and correct(key,answer))
        if accepted and kind in ('KEEP','prefill'):
            saved = len(partial)
        decision = ms()-released
    fallback = arm=='B' and not accepted
    if not accepted:
        answer, stop = stream(current)
        accepted = stop=='stop' and correct(key,answer)
    return dict(case=key,arm=arm,cancelled=stopped=='cancel',received=len(source),available=available,proposed=len(partial),
                release_ms=released,decision=kind,decision_ms=round(decision,1),first_ok=first_ok,
                fallback=fallback,ok=accepted,saved=saved,chars=len(answer),total_ms=ms(),stop=stop)


if __name__=='__main__':
    for i,arm in enumerate(ORDER):
        print(json.dumps(run(CASES[i//2],arm,native='--native' in sys.argv)),flush=True)
