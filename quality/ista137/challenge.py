"""Independent confirmation bank for the expanded verifier. Export only tasks()."""
from copy import deepcopy
from functools import lru_cache
from itertools import combinations, product
import json
from pathlib import Path

from quality.ista135 import PARTS
from quality.ista135.projects import digest
from quality.ista136 import _grade
from quality.ista136.projects import Case, Module
from . import package


def closing_prices(rows):
    return [min(v for t,v in rows if t==day) for day in sorted({t for t,_ in rows})]


def trading_profit(prices, fee):
    # Exhaustive legal transaction pairs on short test vectors.
    def future(start):
        return max([0]+[prices[j]-prices[i]-fee+future(j+2)
                       for i,j in combinations(range(start,len(prices)),2)])
    return future(0)


def shipment_weights(rows):
    return [sum(w for code,w in rows if code==key)
            for key in sorted({key for key,w in rows if w})]


def crate_count(weights, limit):
    # A subset of the as-yet unpacked consignments shares the first crate.
    items = [w for w in weights if w]
    if not items:
        return 0
    if max(items)>limit:
        return -1
    def minimum(remaining):
        if not remaining:
            return 0
        if sum(remaining)<=limit:
            return 1
        first,*rest = remaining
        return 1+min(minimum([x for x,keep in zip(rest,flags) if keep])
                     for flags in product((False,True),repeat=len(rest))
                     if first+sum(x for x,keep in zip(rest,flags) if not keep)<=limit)
    return minimum(items)


def gate_costs(rows):
    return [fee for fee,repeat in rows for _ in range(repeat)]


def route_cost(costs, limit):
    # Enumerate stops, subtracting the largest visited toll for the one coupon.
    def valid(stops):
        path = (0,)+stops+(len(costs)+1,)
        return all(b-a<=limit for a,b in zip(path,path[1:]))
    def price(stops):
        fees = [costs[i-1] for i in stops]
        return sum(fees)-max(fees,default=0)
    return min(price(stops) for n in range(len(costs)+1)
               for stops in combinations(range(1,len(costs)+1),n) if valid(stops))


CASES = (
    Case('exchange','Resale planning',('day','price'),'fee',
         Module(closing_prices,'rows',
                'Each quote is a nonnegative day and price. Use the lowest price quoted for each day. '
                'Return prices in ascending order of distinct days. Keep zero prices. Omit missing days.',
                '[price for day, price in sorted(rows)]'),
         Module(trading_profit,'prices, fee',
                'Start with no stock. On each list entry buy one unit, sell the unit held, or do nothing. '
                'Hold at most one unit, never sell short, and finish empty. After selling, skip the next '
                'list entry entirely. Buy and sell multiple times if useful. Each sale earns its price '
                'minus the nonnegative fee. Each purchase costs its price. Return the maximum net profit. '
                'Doing nothing earns zero. Entries are consecutive trading days regardless of date gaps.',
                'sum(max(0, b-a-fee) for a, b in zip(prices, prices[1:]))'),
         ([[6,6],[2,1],[1,0],[2,4],[3,3],[5,0]],1),
         ([1,2],[2,4],[3,1],[2,0],[4,6]),(0,1,3,6),(0,1,2,5)),
    Case('packing','Consolidated freight crates',('code','weight'),'limit',
         Module(shipment_weights,'rows',
                'Group by consignment code. Sum all weights per code and discard groups with zero total. '
                'Return positive totals in ascending code order. Keep duplicate totals for different codes. '
                'All fields are nonnegative.',
                'sorted(weight for code, weight in rows if weight)'),
         Module(crate_count,'weights, limit',
                'Each positive weight represents one indivisible consignment. Reorder freely. A crate can '
                'hold any number of consignments whose total weight is at most the positive limit. '
                'Return the exact minimum crates needed, -1 if impossible or 0 for no weight. Ignore zero '
                'weights. Lists have at most eight entries. A greedy approximation is insufficient.',
                '(sum(weights)+limit-1)//limit'),
         ([[3,4],[1,4],[4,4],[2,4]],6),
         ([1,2],[2,4],[3,3],[2,1],[4,0]),(1,2,3,5),(3,5,6,8)),
    Case('tollway','Toll coupons',('fee','repeat'),'limit',
         Module(gate_costs,'rows',
                'Each row is a nonnegative toll and a repetition count from zero through two. Expand it '
                'to that many copies of the toll. Return the expanded list in arrival order. Keep free gates.',
                '[fee for fee, repeat in rows]'),
         Module(route_cost,'costs, limit',
                'Start at position 0, pass gates at positions 1 through n with nonnegative tolls costs, '
                'then finish at position n+1. Each step advances by 1 through limit positions inclusive. '
                'Pay only when landing on a gate. One optional coupon makes any single landing free. '
                'Start and finish cost nothing. Return the minimum total paid over all routes. The limit '
                'is positive. You may bypass every gate if the final position is reachable directly.',
                'max(0, sum(costs)-max(costs, default=0))'),
         ([[1,2],[9,1],[3,2],[2,0]],2),
         ([1,2],[2,0],[4,1],[0,1],[7,2]),(0,1,3,7),(1,2,3,5)),
)

# Separate legal inputs for deterministic enumeration, never used to build hidden controls.
EXTRA = {
    'exchange': ([0,1],[1,5],[2,1],[3,0],[4,5],[1,3]),
    'packing': ([1,1],[2,3],[3,2],[4,4],[5,3],[6,1]),
    'tollway': ([2,2],[5,1],[0,2],[6,0],[3,1],[1,1]),
}

VISIBLE = {
    'exchange': [
        ([[1,1],[2,5],[3,1],[4,6]],0), ([[9,8],[1,7],[1,2],[9,6]],1),
        ([[1,1],[2,6],[3,0],[4,1],[5,7]],1), ([[1,4],[3,4]],0),
        ([[7,0],[8,3],[9,9]],2), ([[0,8],[6,2],[7,6]],5)],
    'packing': [
        ([[1,4],[2,4],[3,4]],6), ([[1,1],[1,4],[2,1]],4),
        ([[1,3],[2,3],[3,2],[4,2],[5,2],[6,2]],7),
        ([[2,0]],4), ([[4,1],[3,1],[2,1],[1,1]],4),
        ([[1,6],[2,5],[3,3],[4,2],[5,2],[6,2]],10)],
    'tollway': [
        ([[8,2],[1,2]],1), ([[3,1],[9,1],[7,1]],2),
        ([[2,2],[6,0],[8,2],[3,2]],2), ([[8,0]],1),
        ([[0,2],[5,1],[7,2]],3), ([[2,1],[3,1],[4,2],[1,2]],2)],
}

# Longer paths exercise choices that a four-row prefix cannot distinguish.
LONG = {
    'exchange': [([[i+10,p] for i,p in enumerate(prices)],prices)
                 for prices in product((0,2,6),repeat=5)],
    'packing': [([[i+10,w] for i,w in enumerate(weights)],weights)
                for weights in combinations(range(1,9),5)],
    'tollway': [([[cost,1] for cost in costs],costs)
                for costs in product((0,2,5),repeat=5)],
}


@lru_cache(maxsize=1)
def _bank():
    bank = {}
    for i,case in zip((0,1,5),CASES,strict=True):
        visible = [([rows,k],case.second.fn(case.first.fn(rows),k)) for rows,k in VISIBLE[case.name]]
        exclude = {digest(args[0]) for args,_ in visible} | {digest(case.example[0])}
        first,second,caller = case.checks()
        for rows,values in LONG[case.name]:
            for k in case.settings:
                expected = case.second.fn(values,k)
                second.append(([list(values),k],expected))
                caller.append(([rows,k],expected))
        checks = ([item for item in first if digest(item[0][0]) not in exclude],
                  second,[item for item in caller if digest(item[0][0]) not in exclude])
        job = package(case,i)
        if case.name=='tollway':
            schema = next(p for p in job['context'] if p.endswith('/schema.py'))
            job['files'][schema] = job['files'][schema].replace('if min(row) < 0:', 'if min(row) < 0 or row[1] > 2:')
        bank[case.name] = (case,job,checks,visible)
    return bank


def freeze():
    bank = _bank()
    return dict(tasks=digest([data[1] for data in bank.values()]),
                checks=digest({name:data[2] for name,data in bank.items()}),
                visible=digest({name:data[3] for name,data in bank.items()}),
                extra=digest(EXTRA))


def verified():
    if freeze()!=json.loads(Path(__file__).with_name('challenge.json').read_text()):
        raise ValueError('Challenge inputs or controls changed')
    return _bank()


def tasks():
    return [deepcopy(data[1]) for data in verified().values()]


def counts():
    return {name:dict(zip(PARTS,map(len,data[2]),strict=True)) for name,data in verified().items()}


def grade(name,files):
    return _grade(verified()[name][:3],files)
