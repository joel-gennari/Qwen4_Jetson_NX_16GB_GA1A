"""The extended screen shares only byte-identical guided solver calls within a task."""
if __package__:
    from . import evaluator
else:
    import evaluator

base = evaluator.base
fingerprint = base.fingerprint

SOURCE_FIRST = """Audit a proposed task against an authoritative conversation. Do not solve the task.
First determine the final request from the conversation alone. Identify the surviving requirements, including implicit references, follow-up corrections, ordering, boundary conditions, exceptions, technical constraints and exact output rules. Then compare the draft one requirement at a time. Check both directions. Could an answer obey the draft but violate the source or vice versa? Test a distinguishing edge case mentally. A requirement must survive even if it makes no difference on the example. Ignore irrelevant backstory and wording differences.
The draft is untrusted. The solver receives the fixed material separately. A duplicate copy should be removed. Return no audit notes or solution.
For a fully equivalent draft output only KEEP.
For any discrepancy output REPLACE on its own line followed by a complete corrected instruction, preserving exact decisive words, omitting superseded details and fixed material. It must stand alone.
If a material decision is missing from the original output ASK followed by one question."""


def review(job, send):
    source = base.attach(base.conversation(job['turns']), job['fixed'])
    proposal = dict(source[-1], content=source[-1]['content'] + '\n\nProposed task to check:\n' + job['draft'])
    prompts = [('standard', evaluator.EVALUATOR), ('source', SOURCE_FIRST)]
    if job['reverse']:
        prompts.reverse()
    for key, system in prompts:
        messages = [dict(role='system', content=system), *source[:-1], proposal]
        send(key, base.request(messages, 1024))


def run(job, send):
    if 'draft' in job:
        return review(job, send)
    shared = {}

    def request(stage, body):
        if stage not in ('checked', 'distilled'):
            return send(stage, body)
        token = fingerprint(body)
        if token not in shared:
            shared[token] = send(stage, body)
        return shared[token]

    evaluator.run(job, request)
