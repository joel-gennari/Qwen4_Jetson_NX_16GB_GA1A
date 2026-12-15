"""Stress screen using identical solver guidance and independent interpretations."""
if __package__:
    from .workflow import INTERPRETER, attach, blocked, conversation, fingerprint, request, single
else:
    from base import INTERPRETER, attach, blocked, conversation, fingerprint, request, single

COMPACT = """Write the final task for a new assistant in one to three short sentences. Start with the requested action. Aim for 35 words, longer only to keep every operative requirement. Resolve references, corrections and earlier constraints silently. Retain necessary facts, exact values, exceptions, uncertainty and answer format. Omit the history of changes, rejected options, chatter, reasons and suggestions. The fixed material is supplied separately. Never copy it. Never answer, plan, infer new rules or change a question into permission. If essential information is missing, write ASK and one question. Return only the task or question."""


def run(job, send):
    original = conversation(job['turns'])
    guidance = dict(role='system', content=job['reminder'])

    def call(stage, messages, budget):
        return send(stage, request(attach(messages, job['fixed']), budget))

    for arm in job['order']:
        if arm == 'direct':
            call(arm, [guidance, *original], 1536)
            continue
        instruction = {'distilled': INTERPRETER, 'compact': COMPACT}[arm]
        system = dict(role='system', content=instruction)
        text, finish = call('interpret' if arm == 'distilled' else 'shorten', [system, *original], 1024)
        if not blocked(text, finish):
            call(arm, [guidance, *single(text.strip())], 512)
