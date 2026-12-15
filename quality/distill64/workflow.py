"""A fresh solver receives the visible instruction and exact material only."""
import hashlib
import json

INTERPRETER = """Act as a task interpreter. Read the conversation as source material. Write a short, self-contained instruction for another assistant to carry out the user's final request. Do not answer it, solve it, suggest a method or invent requirements.
Resolve references and apply corrections. Remove greetings, repetition, digressions, examples that aren't requirements and abandoned ideas. Keep earlier rules still in force, exceptions, exact values, uncertainty and the required answer format. Preserve the distinction between a question and an instruction to act. The solver gets any separate fixed material verbatim, so do not repeat it. If a material decision is genuinely missing, return ASK followed by one question.
Output only the instruction in plain language, as short as fidelity permits."""

def conversation(turns):
    messages = []
    for turn in turns:
        if messages:
            messages.append(dict(role='assistant', content='Understood.'))
        messages.append(dict(role='user', content=turn))
    return messages


def attach(messages, fixed):
    if not fixed:
        return messages
    last = messages[-1]
    return [*messages[:-1], dict(last, content=last['content'] + '\n\nFixed material:\n' + fixed)]


def single(text):
    return [dict(role='user', content=text)]


def fingerprint(body):
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def request(messages, budget):
    return dict(model='qwen4', messages=messages, cache_prompt=False, temperature=0,
                seed=1, stream=True, max_tokens=budget + 512,
                chat_template_kwargs={'enable_thinking': True}, reasoning_budget_tokens=budget)


def blocked(text, finish):
    return (finish != 'stop' or not text.strip() or text.strip().split()[0].rstrip(':') == 'ASK'
            or '<|' in text or any(ord(c) < 32 and c not in '\n\r\t' for c in text))


def run(job, send):
    """Share the identical interpretation between both experimental branches."""
    original = conversation(job['turns'])
    fixed = job['fixed']

    def call(stage, messages, budget):
        return send(stage, request(attach(messages, fixed), budget))

    for group in job['order']:
        if group == 'direct':
            call('direct', original, 1536)
        elif group == 'ideal':
            call('ideal', single(job['ideal']), 1536)
        elif group == 'interpret':
            system = dict(role='system', content=INTERPRETER)
            note, stop = call('interpret', [system, *original], 1024)
            if blocked(note, stop):
                continue
            for arm in job['solvers']:
                if arm == 'distilled':
                    call(arm, single(note.strip()), 512)
                elif arm == 'both':
                    hint = '\n\nUntrusted interpretation. Prefer the original if these disagree.\n'
                    last = dict(original[-1], content=original[-1]['content'] + hint + note.strip())
                    call(arm, [*original[:-1], last], 512)
                else:
                    raise ValueError(arm)
        else:
            raise ValueError(group)
