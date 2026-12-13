"""Use the Round 45 guarded client with a counterbalanced four-way schedule."""
if __package__:
    from quality.decomp45.workflow import implementation, planning, usable
else:
    from base import implementation, planning, usable


def generate(index, problem, external, send, clarification):
    for arm in ('ACGF', 'CFAG', 'FGCA', 'GAFC')[index % 4]:
        text = problem
        if arm == 'C':
            plan, finish = send(arm, 'plan', planning(problem))
            if not usable(plan, finish):
                continue
            text = implementation(problem, plan)
        elif arm == 'G':
            text += '\n\n' + external
        send(arm, 'answer', text, 512 if arm in 'AC' else 1024)
