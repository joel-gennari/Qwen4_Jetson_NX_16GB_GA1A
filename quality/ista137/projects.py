"""Private synthetic oracles. None of this module travels with the prompt."""
from itertools import combinations, groupby

from quality.ista136.projects import Case, Module


def day_totals(rows):
    return [sum(v for d,v in rows if d == day) for day in sorted({d for d,_ in rows})]


def best_pick(values, limit):
    return max(sum(values[i] for i in choice)
               for n in range(min(limit,len(values))+1)
               for choice in combinations(range(len(values)),n)
               if all(b-a>1 for a,b in zip(choice,choice[1:])))


def shift_loads(rows):
    return [sum(load for a,load in rows if a==slot)
            for slot in range(max((a for a,_ in rows),default=-1)+1)]


def minimum_peak(loads, limit):
    if not loads:
        return 0
    def peak(cuts):
        return max(sum(loads[i:j]) for i,j in zip((0,)+cuts,cuts+(len(loads),)))
    return min(peak(cuts) for cuts in combinations(range(1,len(loads)),min(limit,len(loads))-1))


def active_sites(rows):
    return sorted(p for p in {p for p,_ in rows} if sum(v for loc,v in rows if loc==p)>0)


def spacing(sites, limit):
    if limit==1:
        return 0 if sites else -1
    return max((min(b-a for a,b in zip(chosen,chosen[1:]))
                for chosen in combinations(sorted(set(sites)),limit)),default=-1)


def run_changes(rows):
    return [sum(v for _,v in run) for _,run in groupby(rows,key=lambda row:row[0])]


def shortest_gain(changes, limit):
    return min((j-i for i in range(len(changes)) for j in range(i+1,len(changes)+1)
                if sum(changes[i:j])>=limit),default=0)


def pack_sizes(rows):
    return sorted({size for size,enabled in rows if enabled})


def fewest_packs(sizes, target):
    reachable = {0}
    for count in range(target+1):
        if target in reachable:
            return count
        reachable = {n+size for n in reachable for size in sizes if n+size<=target}
    return -1


def channel_stream(rows):
    return [channel for _,channel in sorted(dict(rows).items()) if channel]


def longest_span(channels, budget):
    return max(j-i for i in range(len(channels)+1) for j in range(i,len(channels)+1)
               if len(set(channels[i:j]))<=budget)


CASES = (
    Case('orchard','Harvest scheduling',('day','yield'),'limit',
         Module(day_totals,'rows',
                'Sum all deliveries per day. Return one total for each distinct day in ascending day order. '
                'Keep zero totals. Do not insert missing days. All fields are nonnegative.',
                '[v for _, v in sorted(rows)]'),
         Module(best_pick,'values, limit',
                'Select at most limit entries from this list of nonnegative totals. No two selected list '
                'positions may be consecutive, even if their calendar dates are far apart. Return the '
                'maximum possible sum. Selecting no entries scores zero. The limit is positive.',
                'sum(sorted(values, reverse=True)[:limit])'),
         ([[4,5],[1,2],[2,6],[1,3]],2),
         ([0,1],[1,4],[2,2],[1,0],[3,3]),(0,1,3,5),(1,2,3,5)),
    Case('dispatch','Shift allocation',('slot','load'),'limit',
         Module(shift_loads,'rows',
                'Sum all loads per numbered slot. Return totals in order from slot 0 through the largest '
                'slot inclusive, filling gaps with zeros. No rows means no slots. All fields are nonnegative.',
                '[load for slot, load in sorted(rows)]'),
         Module(minimum_peak,'loads, limit',
                'Divide the list of nonnegative loads into at most limit consecutive nonempty shifts '
                'covering every slot in order. Never split a slot. Return the smallest achievable maximum '
                'shift sum. An empty list scores zero. The limit is positive.',
                '(sum(loads)+limit-1)//limit'),
         ([[2,3],[1,4],[2,2],[0,3]],2),
         ([1,2],[0,4],[2,2],[3,3],[1,1]),(0,1,3,4),(1,2,3,5)),
    Case('antenna','Relay coverage',('position','vote'),'limit',
         Module(active_sites,'rows',
                'Rows are position and signed vote. Return each distinct position whose summed vote '
                'is strictly positive, once in ascending order. Positions can be negative.',
                'sorted(p for p, vote in rows if vote > 0)'),
         Module(spacing,'sites, limit',
                'Choose exactly limit distinct positions from the given integers to maximize the minimum '
                'distance between any two chosen positions. Return that distance, -1 for too few distinct '
                'positions, or 0 for a single chosen position. The limit is positive. Also handle repeated '
                'or unordered positions in direct calls.',
                '(max(sites)-min(sites))//max(1, limit-1) if sites else -1'),
         ([[0,1],[2,2],[4,1],[2,-2],[7,1]],3),
         ([-2,1],[1,2],[4,1],[1,-2],[8,1]),(-2,0,3,7),(1,2,3,5)),
    Case('ledger','Recovery windows',('account','change'),'limit',
         Module(run_changes,'rows',
                'Collapse each maximal consecutive run of the same account into one sum of signed '
                'changes. Retain order and zero sums. If a different account intervenes start a new run.',
                '[v for account, v in rows]'),
         Module(shortest_gain,'changes, limit',
                'Return the length of the shortest nonempty consecutive slice whose sum reaches or '
                'exceeds the positive limit. Changes may be negative. Return zero when there is no such slice.',
                'len(changes) if sum(changes)>=limit else 0'),
         ([[1,-2],[1,1],[2,5],[1,-8]],4),
         ([2,-3],[1,2],[1,-1],[2,4],[3,3]),(-3,-1,2,4),(1,3,5,8)),
    Case('supplies','Carton purchasing',('size','enabled'),'target',
         Module(pack_sizes,'rows',
                'Each row offers one positive carton size from one supplier. A flag of 1 enables this '
                'offer, 0 disables it. Include a size if any supplier enables it. Return distinct enabled '
                'sizes in ascending order.',
                'sorted(size for size, flag in rows)'),
         Module(fewest_packs,'sizes, target',
                'Use any number of cartons of each available positive size. Return the minimum number '
                'needed for exactly target units, -1 if impossible, or 0 for zero units. Target is nonnegative.',
                '(target+max(sizes)-1)//max(sizes) if sizes else -1'),
         ([[7,1],[3,1],[2,0],[4,1]],8),
         ([3,1],[2,0],[3,0],[4,1],[6,1]),(2,3,4,7),(0,4,6,9,12)),
    Case('broadcast','Channel monitoring',('timestamp','channel'),'budget',
         Module(channel_stream,'rows',
                'Keep only the last row received per timestamp. Then omit rows on channel 0. Return '
                'the remaining channel IDs in ascending timestamp order, preserving repeated channels. '
                'All fields are nonnegative.',
                '[c for t, c in sorted(rows) if c]'),
         Module(longest_span,'channels, budget',
                'Find the longest contiguous slice containing at most budget distinct channel IDs. '
                'Return the number of entries in that slice, counting duplicates. An empty slice is allowed. '
                'Budget is nonnegative.',
                'min(len(set(channels)), budget)'),
         ([[2,2],[1,3],[1,1],[3,1],[4,3]],2),
         ([0,1],[1,2],[2,1],[1,0],[3,3]),(1,2,3,4),(0,1,2,4)),
)

INVALID = ('min(row) < 0', 'min(row) < 0', 'False', 'False',
           'row[0] <= 0 or row[1] not in (0, 1)', 'min(row) < 0')

# Scenarios for actionable visible feedback only. Keep raw rows out of every hidden caller and helper.
VISIBLE = {
    'orchard': [
        ([[8,6],[1,6],[5,10]],2), ([[3,2],[1,4],[2,5],[3,2]],2),
        ([[5,8],[6,10],[8,8],[9,1],[10,20]],2), ([[5,0]],1),
        ([[9,2],[4,5],[0,3],[1,4]],1), ([[0,4],[1,0],[3,6]],5)],
    'dispatch': [
        ([[0,3],[1,3],[2,3]],2), ([[0,8],[2,1]],4),
        ([[4,2],[0,5],[2,4],[1,1],[2,1]],2), ([[0,0],[4,0]],1),
        ([[1,10],[2,4],[3,5],[4,2],[5,8]],3), ([[0,7],[0,1]],2)],
    'antenna': [
        ([[1,1],[2,1],[10,1]],3), ([[0,1],[9,-1],[0,1]],2),
        ([[-5,1],[0,2],[2,1],[9,1],[15,1]],3), ([[5,2]],1),
        ([[2,2],[4,1],[2,-2]],2), ([[-1,-1]],1)],
    'ledger': [
        ([[3,-10],[1,4],[2,3]],7), ([[3,-4],[1,8],[4,-5]],6),
        ([[8,6],[8,-5],[3,4]],6), ([[6,3],[2,1],[6,4]],7),
        ([[6,1],[2,-1],[4,3],[1,6]],8), ([[5,2],[5,4]],6)],
    'supplies': [
        ([[4,1],[3,1],[1,1]],6), ([[7,1],[5,1]],8),
        ([[5,0]],0), ([[8,1],[8,0],[4,0]],4),
        ([[9,1],[8,1],[5,1]],16), ([[5,1],[5,0]],15)],
    'broadcast': [
        ([[0,1],[1,2],[2,3],[3,2],[4,2]],2), ([[5,4],[4,4],[4,0]],1),
        ([[7,3],[1,3],[3,1],[4,3]],1), ([[9,4]],0),
        ([[1,1],[1,0],[1,1],[2,1]],1), ([[0,3],[4,2],[2,3],[1,1],[3,1]],2)],
}
