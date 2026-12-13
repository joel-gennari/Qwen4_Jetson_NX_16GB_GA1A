"""Same guarded runner and original prompt. Change only the planning request or budget."""
if __package__:
    from quality.decomp45.workflow import implementation, usable
else:
    from base import implementation, usable

DESIGN = """For this planning step only, defer coding. Give the implementer a concrete algorithm in up to 100 words. Specify the state and its precise meaning, initial values, transitions in the right order, and how to derive the return value. For each choice explain which alternatives must remain possible. Check one tiny boundary case against the caller. Follow only the supplied contract. No Python or questions. Return only the plan."""


def generate(index, problem, external, send, clarification):
    for arm in ('JK' if index % 4 in (0, 3) else 'KJ'):
        if arm == 'J':
            plan, finish = send(arm, 'plan', problem+'\n\n'+DESIGN)
            if usable(plan, finish):
                send(arm, 'answer', implementation(problem, plan))
        else:
            send(arm, 'answer', problem, 2048)
