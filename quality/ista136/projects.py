"""Authored business rules, check generators and independent expected values."""
from dataclasses import dataclass
from itertools import accumulate

from quality.ista110.repairs import vectors
from quality.ista135.projects import Module, digest


@dataclass(frozen=True)
class Case:
    name: str
    title: str
    fields: tuple
    parameter: str
    first: Module
    second: Module
    example: tuple
    alphabet: tuple
    domain: tuple
    settings: tuple

    def checks(self):
        rows, callers = [], []
        raw, setting = self.example
        for record in vectors(self.alphabet, 4):
            if record == raw:
                continue
            expected = self.first.fn(record)
            if int(digest(record), 16) % 3:
                rows.append(([record], expected))
            else:
                callers.extend(([record, option], self.second.fn(expected, option))
                               for option in self.settings)
        callers.insert(0, ([raw, setting], self.second.fn(self.first.fn(raw), setting)))
        direct = [([values, option], self.second.fn(values, option))
                  for values in vectors(self.domain, 4) for option in self.settings]
        return rows, direct, callers


def latest_weights(rows):
    def final(key):
        return max((rev, i, kg) for i,(item,rev,kg) in enumerate(rows) if item == key)[-1]
    return [final(key) for key in sorted({item for item,_,_ in rows})]


def excess_blocks(weights, allowance):
    return sum(len(range(allowance, w, 5)) for w in weights)


def outage_lengths(rows):
    busy = sorted({minute for start,end in rows for minute in range(start,end)})
    runs = []
    for i, minute in enumerate(busy):
        if i == 0 or busy[i-1] != minute-1:
            runs.append(0)
        runs[-1] += 1
    return runs


def breach_points(lengths, grace):
    return sum(1 if offset < 2 else 3 for length in lengths for offset in range(length-grace))


def contributor_totals(rows):
    totals = [sum(delta for author,delta in rows if author == key)
              for key in sorted({author for author,_ in rows})]
    return [n for n in totals if n > 0]


def royalty_due(totals, percent):
    return sum((n*percent+50)//100 for n in totals)


def route_legs(rows):
    stops = [[0,0], *rows, [0,0]]
    return [abs(x-a)+abs(y-b) for (x,y),(a,b) in zip(stops,stops[1:]) if (x,y)!=(a,b)]


def travel_days(legs, limit):
    # Find the minimum by testing every last break. A single leg always fits alone.
    counts = [0]
    for end in range(1,len(legs)+1):
        counts.append(1+min(counts[start] for start in range(end)
                            if start==end-1 or sum(legs[start:end])<=limit))
    return counts[-1]


def usage_deltas(rows):
    latest = dict(rows)
    readings = [latest[key] for key in sorted(latest)]
    return [(b-a)%100 for a,b in zip(readings, readings[1:])]


def peak_window(deltas, width):
    sums = list(accumulate(deltas, initial=0))
    return max((b-a for a,b in zip(sums,sums[width:])), default=0)


def open_invoices(rows):
    balances = []
    for kind, value in rows:
        if kind == 1:
            balances.append(value)
        else:
            prefix = list(accumulate(balances, initial=0))
            balances = [b-max(a,value) for a,b in zip(prefix,prefix[1:]) if b>value]
    return balances


def collection_fee(balances, minimum):
    return sum(max(minimum,len(range(0,b,10))) for b in balances)


CASES = (
    Case('freight', 'Container excess weight', ('container', 'revision', 'kilograms'), 'allowance',
         Module(latest_weights, 'rows',
                'For each container select the greatest revision. If revisions tie, take the last '
                'matching row in input order. Return only the winning integer weights, in order '
                'of ascending container ID. Zero kilograms is a valid reading.',
                '[weight for key, revision, weight in sorted(rows)]'),
         Module(excess_blocks, 'weights, allowance',
                'Deduct the nonnegative allowance separately per weight. Charge one block per '
                'started 5 kg of excess. Return the total number of blocks as an integer.',
                'sum(max(0, weight - allowance) // 5 for weight in weights)'),
         ([[2,1,9],[1,3,7],[1,2,18],[2,1,12]],5),
         ([1,2,5],[1,1,0],[2,1,14],[1,2,7],[2,1,3]), (0,4,5,11), (0,3,5,10)),
    Case('outages', 'Service interruption penalties', ('start', 'end'), 'grace',
         Module(outage_lengths, 'rows',
                'Rows give half-open intervals [start, end) in integer minutes, start <= end. '
                'Ignore empty intervals. Merge overlaps AND touching intervals, including chains. '
                'Return the lengths of the resulting uninterrupted outages in chronological order.',
                '[end - start for start, end in sorted(rows)]'),
         Module(breach_points, 'lengths, grace',
                'The first grace minutes of each outage are free. Each of the next two minutes '
                'costs one point. Every later minute costs three points. Return total points.',
                'sum(max(0, length - grace) for length in lengths)'),
         ([[4,9],[1,4],[2,3],[12,12],[13,15]],2),
         ([0,2],[1,5],[5,6],[8,11],[7,7]), (1,2,5,10), (0,1,4)),
    Case('royalties', 'Creator payout settlement', ('creator', 'cents'), 'percent',
         Module(contributor_totals, 'rows',
                'Rows contain a creator ID and a signed change in cents. Include all adjustments '
                'before filtering. Return positive net cent amounts only, ordered by ascending '
                'creator ID. Two creators may have the same amount.',
                'sorted(cents for creator, cents in rows if cents > 0)'),
         Module(royalty_due, 'totals, percent',
                'Compute each creator share as a whole percent (0 through 100) of their total. '
                'Round each share to nearest cent with exact halves rounded up. Return the sum '
                'of those rounded integer shares. Use integer arithmetic.',
                'sum(totals) * percent // 100'),
         ([[2,4],[1,3],[2,-1],[3,-9]],50),
         ([1,3],[2,4],[2,-3],[1,-1],[3,6]), (1,2,5,18), (0,25,50,73,100)),
    Case('courier', 'Courier travel days', ('east', 'north'), 'limit',
         Module(route_legs, 'rows',
                'Visit each coordinate pair in the given order, starting at the depot [0,0] '
                'and returning there after the final stop. Return one Manhattan distance per '
                'leg. Omit zero-length legs. Do not sort the stops.',
                '[abs(x) + abs(y) for x, y in rows]'),
         Module(travel_days, 'legs, limit',
                'Return the minimum number of travel days, preserving leg order. A day can '
                'cover consecutive whole legs totalling at most limit. A leg over limit gets '
                'a day by itself. The limit is positive. An empty route uses no days.',
                '(sum(legs) + limit - 1) // limit'),
         ([[2,0],[2,0],[2,2],[0,2]],3),
         ([0,0],[1,0],[0,3],[-2,1],[2,-2]), (1,2,3,7), (1,3,5,10)),
    Case('metering', 'Rolling energy peaks', ('minute', 'counter'), 'width',
         Module(usage_deltas, 'rows',
                'Readings arrive out of order. At the same minute, the last row in input '
                'order wins. Sort the surviving readings by minute. Return the consumption '
                'between each adjacent pair. A decreasing counter wraps at 100. Counter values '
                'are 0 through 99. Equal readings mean no consumption.',
                '[b[1] - a[1] for a, b in zip(rows, rows[1:])]'),
         Module(peak_window, 'deltas, width',
                'Return the highest sum over exactly width consecutive consumption values, '
                'including overlapping windows. Width is positive. Return zero if no complete '
                'window exists.',
                'sum(sorted(deltas, reverse=True)[:width])'),
         ([[4,8],[1,96],[2,2],[3,3],[4,9]],2),
         ([1,95],[2,0],[2,93],[3,9],[4,9]), (0,1,4,12), (1,2,3,5)),
    Case('invoices', 'Open invoice recovery', ('kind', 'amount'), 'minimum',
         Module(open_invoices, 'rows',
                'Process positive amounts in order. Kind 1 opens a new invoice. Kind 2 is a '
                'payment that reduces the oldest remaining invoices first, carrying the balance '
                'of that payment across as many invoices as needed. Discard excess immediately. '
                'Return only unpaid amounts, oldest first, omitting settled invoices.',
                '[value for kind, value in rows if kind == 1]'),
         Module(collection_fee, 'balances, minimum',
                'Per unpaid invoice, charge one unit per started ten units of unpaid amount, '
                'subject to a nonnegative minimum per invoice. Return the total fee.',
                'max(minimum, sum(balances) // 10)'),
         ([[2,4],[1,5],[1,19],[2,8],[1,4]],1),
         ([1,5],[2,4],[1,19],[2,12],[1,9]), (1,10,11,34), (0,1,3)),
)
