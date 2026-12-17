"""Only classify steps with two adjacent counters and unambiguous output type."""


def bands(marks, proposed, accepted):
    counts = {k:[0,0] for k in ('reason','answer','unknown')}
    if proposed%4 or not 0<=accepted<=proposed:
        return None
    groups = {}
    last = 0
    for n,a,phase in marks:
        if n<=0 or n%4 or n<last or n>proposed:
            return None
        last = n
        value,labels = groups.setdefault(n,(a,set()))
        if value!=a:
            return None
        if phase!='other':
            labels.add(phase)
    groups.setdefault(proposed,(accepted,set()))
    previous = total = 0
    for n,(a,labels) in groups.items():
        delta, gained = n-previous, a-total
        if not 0<=gained<=delta:
            return None
        key = 'unknown'
        if delta==4 and labels in ({'reason'},{'answer'}):
            key = next(iter(labels))
        counts[key][0] += delta
        counts[key][1] += gained
        previous,total = n,a
    return counts if total==accepted else None
