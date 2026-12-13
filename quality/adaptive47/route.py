"""Stateless choice, without examples, grading, or information from other tasks."""
from quality.decomp45.workflow import implementation, planning, usable

OPTIONS = {
    'DIRECT': 'Use a single call with 1,024 thinking tokens to produce the function.',
    'PLAN': 'Use 512 thinking tokens to write a short ordered plan of rules and an edge case, then another 512 to implement from the original plus the plan.'
}
GUIDANCE = {
    'predict': 'Which workflow is more likely to solve this task correctly? Consider how you would tackle it and what you might get wrong. Ignore speed.',
    'risk': 'Identify the main source of error privately. Prefer PLAN when an explicit sequence of constraints prevents omissions. Prefer DIRECT when the key challenge is deriving an algorithm, keeping an invariant, or doing precise calculations that a short handoff could distort.'
}


def prompt(problem, policy, reverse=False):
    names = ('PLAN','DIRECT') if reverse else ('DIRECT','PLAN')
    menu = '\n'.join(name+' = '+OPTIONS[name] for name in names)
    return (problem+'\n\nFor this preliminary step only, choose how to solve the above task. '
            'Do not implement it yet.\n'+menu+'\n'+GUIDANCE[policy]+
            '\nRespond with exactly one workflow name from the menu. No explanation or code.')


def choice(reply, finish):
    name = reply.strip()
    if finish == 'stop' and name in OPTIONS:
        return name, True
    return 'PLAN', False


def solve(problem, name, send):
    if name == 'PLAN':
        plan, finish = send(planning(problem), 1024, 512)
        if not usable(plan, finish):
            raise ValueError('Unusable plan')
        return send(implementation(problem, plan), 3072, 512)
    if name == 'DIRECT':
        return send(problem, 3072, 1024)
    raise ValueError('Unknown workflow')
