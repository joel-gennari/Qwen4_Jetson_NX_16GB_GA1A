"""Group only complete four-token draft steps. No text or event sequence is retained."""


def split(marks, proposed, accepted):
    groups = {name:[0]*5 for name in ('reason','answer','unknown')}
    if proposed % 4 or not 0 <= accepted <= proposed:
        return None
    previous = 0
    steps = {}
    for n,a,phase in marks:
        if n < previous or n % 4 or n > proposed or a > accepted:
            return None
        previous = n
        count,phases = steps.setdefault(n, (a,set()))
        if a != count:
            return None
        if phase != 'other':
            phases.add(phase)
    if len(steps) != proposed//4:
        return None
    last = 0
    for i in range(4,proposed+1,4):
        if i not in steps:
            return None
        a,phases = steps[i]
        if not 0 <= a-last <= 4:
            return None
        phase = 'reason' if phases=={'reason'} else 'answer' if phases=={'answer'} else 'unknown'
        groups[phase][a-last] += 1
        last = a
    return groups if last==accepted else None
