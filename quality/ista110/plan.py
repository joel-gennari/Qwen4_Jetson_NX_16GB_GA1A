"""A matched repair comparison. Export only schedule() to the lab server."""
from hashlib import sha256
import json
from portability.workflows import guided
from ista.repair import focused

LIMIT = 1024
BUDGETS = {'direct':0, 'guided0':0, 'repair0':0, 'guided256':256,
           'repair256':256, 'guided512':512, 'repair512':512}
ARMS = tuple(BUDGETS)
CHALLENGE = ('direct','focused0','focused256','focused512','guided512')
FOCUSED = {'focused0':0,'focused256':256,'focused512':512}
ALL_BUDGETS = BUDGETS | FOCUSED
REPAIR = """Treat the written contract as authoritative. Trace what the caller passes in and what it does with the result. Find a small counterexample to the existing implementation. Check the new logic against that case and a different boundary before answering. Preserve working cases. Return only the complete corrected helper in one Python code fence."""


def digest(text):
    return sha256(text.encode()).hexdigest()


def jobs(c, arms):
    base = c.prompt
    specialist = guided(base)
    if specialist == base:
        raise ValueError('No specialist for '+c.id)
    for arm in arms:
        if arm == 'direct':
            prompt = base
        elif arm.startswith('guided'):
            prompt = specialist
        elif arm in FOCUSED:
            prompt = focused(base)
        else:
            prompt = base+'\n\n'+REPAIR
        yield dict(name=c.id, kind='repair', arm=arm, budget=ALL_BUDGETS[arm],
                   limit=LIMIT, prompt=prompt)


def schedule(cases, arms):
    if not arms or len(set(arms))!=len(arms) or not set(arms)<=ALL_BUDGETS.keys():
        raise ValueError('Invalid study arms')
    output = []
    for i,c in enumerate(cases):
        offset = i % len(arms)
        order = arms[offset:]+arms[:offset]
        output.extend(jobs(c, order))
    return output


def signature(cases):
    # Include the private checks in the local freeze, separately from the public prompts.
    return digest(json.dumps([(c.id,c.prompt,c.example,c.checks,c.caller_checks) for c in cases]))


def resolve(stage):
    from quality.ista110.repairs import DEV, HOLDOUT
    if stage=='dev':
        return DEV, ARMS
    if stage=='confirm':
        from quality.ista110.selection import CONFIRM
        return HOLDOUT, CONFIRM
    if stage=='challenge':
        from quality.ista112.repairs import CASES
        return CASES, CHALLENGE
    if stage=='branch':
        from quality.ista114.repairs import CASES
        return CASES, ('direct', 'focused0', 'guided512')
    if stage=='evidence':
        from quality.ista115.evidence import CASES
        return CASES, ('direct', 'guided512')
    raise ValueError('Unknown stage')
