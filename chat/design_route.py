"""Optional isolated design votes. Only an allowlisted class can affect the answer."""
from http.client import HTTPException
import json
import re

import specialists

COMMAND = '/auto-design'
CODES = {'F': 'frontend', 'C': 'design-critique', 'W': 'ux-writing', 'G': 'general'}
INSTRUCTION = """Classify only the work the user wants delivered. Do not solve the request.
First check for multiple distinct deliverables. If they want BOTH feedback and implementation, BOTH wording and layout, or any two different kinds of work, return G. A constraint on one deliverable is not a second deliverable.
G = mixed, ambiguous, non-UI work or other programming.
W = only write or revise words that users see in the interface.
F = only implement or change a visible interface or its interactions.
C = only evaluate an interface or identify design or usability problems.
When unsure return G. Reply with exactly one uppercase letter.
Request: """


def command(text):
    prefix = specialists.PREFIX.match(text)
    if prefix and prefix[1].casefold() == COMMAND[1:]:
        task = text[prefix.end():].strip()
        nested = specialists.PREFIX.match(task)
        if not task or (nested and nested[1].casefold() in (*specialists.COMMANDS, COMMAND[1:])):
            raise ValueError('Use one workflow command followed by a task.')
        return task
    return None


def selector(question, reverse):
    lines = INSTRUCTION.splitlines(keepends=True)
    if reverse:
        lines[2:6] = lines[2:6][::-1]
    return ''.join(lines) + question


def vote(post, prompt):
    payload = dict(model='qwen4', qwen4_mode='coding', stream=True, cache_prompt=False,
                   messages=[dict(role='user', content=prompt)], temperature=0, seed=1,
                   max_tokens=12, chat_template_kwargs={'enable_thinking': False})
    parts = []
    stop = None
    with post('v1/chat/completions', payload) as response:
        for raw in response:
            if not raw.startswith(b'data: '):
                continue
            if raw.strip() == b'data: [DONE]':
                break
            event = json.loads(raw[6:])
            if event.get('error'):
                return None
            for choice in event.get('choices', []):
                delta = choice.get('delta') or {}
                if (stop or delta.get('reasoning') or delta.get('reasoning_content')
                        or delta.get('tool_calls') or delta.get('function_call')):
                    return None
                parts.append(delta.get('content') or '')
                stop = choice.get('finish_reason')
    if stop == 'stop':
        return CODES.get(''.join(parts).strip())


def choose(task, post):
    if len(task.encode()) > 16384:
        return 'general'
    try:
        first = vote(post, selector(task, False))
        second = vote(post, selector(task, True))
    except (HTTPException, OSError, ValueError, TypeError, AttributeError, RuntimeError):
        return 'general'
    return first if first and first == second else 'general'


# Use the measured review decoding only on explicitly constrained work.
EXACT = re.compile(r'\b(?:return|respond|output|reply|provide|give|supply)\s+(?:with\s+)?'
                   r'(?:only|just|exactly)\b|\b(?:no (?:quotes|markdown|spaces|separators)|'
                   r'without (?:a )?(?:code fence|markdown|spaces))\b', re.I)


def pending(task):
    options = []
    for code, key in CODES.items():
        if code != 'G':
            choice = profile(task, key)
            options.append(choice['label'] + '\n' + choice['guidance'])
    return dict(key='auto-design', label='Choose design workflow', source='On send',
                guidance='Two short votes on the task only. Agreement selects one of the following. '
                         'Otherwise use general chat.\n\n' + '\n\n'.join(options))


def profile(task, key):
    if key == 'general':
        result = dict(key=key, label='General', guidance='')
    else:
        result = specialists.select('/' + key + ' ' + task)
    result['source'] = 'Model selection'
    if EXACT.search(specialists.LITERAL.sub(' ', task)):
        result['exact'] = True
    return result
