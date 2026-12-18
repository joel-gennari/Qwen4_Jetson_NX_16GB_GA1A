"""Independent confirmation after selection. Never export test inputs or expected answers."""
import json
from pathlib import Path

from quality.ista135.projects import Module, make, vectors, digest


def levels(changes):
    balances = [0]
    for change in changes:
        balances.append(max(balances[-1]+change,0))
    return balances[1:]


def shortages(stock, limit):
    return sum(v < limit and (not i or stock[i-1]>=limit) for i,v in enumerate(stock))


def route(parts):
    path = []
    for item in parts:
        if item == '..':
            path = path[:-1]
        elif item not in ('', '.'):
            path = path + [item]
    return path


def distance(path, dest):
    for i, (a,b) in enumerate(zip(path,dest)):
        if a != b:
            return len(path)+len(dest)-2*i
    return abs(len(path)-len(dest))


def best_times(attempts):
    return [[key,min(v for k,v in attempts if k==key)] for key in sorted({k for k,v in attempts})]


def podium(results, rank):
    order = sorted({v for k,v in results})
    return sorted(k for k,v in results if order.index(v)+1==rank)


def durations(stamps):
    return [b-a for a,b in zip(stamps[::2],stamps[1::2])]


def longest_shift(minutes, cap):
    return max((j-i for i in range(len(minutes)) for j in range(i+1,len(minutes)+1)
                if sum(minutes[i:j])<=cap), default=0)


def cases():
    yield make('stock_log',
        Module(levels,'changes',
               'Start with zero stock. Apply signed changes in order, clamping to zero after every '
               'change. Return the stock list after each change, excluding the initial state.',
               '[sum(changes[:i+1]) for i in range(len(changes))]'),
        Module(shortages,'stock, limit',
               'Count maximal consecutive stretches strictly below limit in the stock list.',
               'sum(x < limit for x in stock)'),
        ([-2,1,0,3,-4],2), vectors([-4,-1,0,2,3],4), vectors([0,1,3,5],4), [(0,),(1,),(3,)])
    yield make('relative_route',
        Module(route,'parts',
               'From root, apply a list of path segments. Skip empty strings and dot, pop one '
               'directory on double dot if possible, and append other names. Return a list of names.',
               '[s for s in parts if s not in ("", ".")]'),
        Module(distance,'path, dest',
               'Both are normalized lists of directory names starting at the same root. Return '
               'the minimum number of parent or child moves from path to dest in a directory tree.',
               'abs(len(path)-len(dest))'),
        (['a','b','..','c'],['a','d']), vectors(['','.', '..','a','b'],4), vectors(['a','b','c'],4),
        [([],),(['a'],),(['a','b'],),(['b','a','c'],)])
    attempts = [[1,4],[2,4],[1,7],[2,8],[3,7],[3,2]]
    yield make('race_times',
        Module(best_times,'attempts',
               'Each attempt is [runner_id, time]. Return one [runner_id, fastest_time] list '
               'per runner, sorted by runner_id ascending. Lower time wins.',
               'sorted(attempts)'),
        Module(podium,'results, rank',
               'Given unique [runner_id, fastest_time] pairs, return sorted runner IDs at the '
               'requested positive rank. Rank 1 is fastest. Equal times share a rank and the next '
               'distinct time takes the next rank. Return [] if absent.',
               '[k for k, t in results if t == rank]'),
        ([[2,5],[1,4],[2,3],[3,4]],2), vectors(attempts,4),
        ([[i+1,t] for i,t in enumerate(ts)] for ts in vectors([2,4,7],4)),
        [(1,),(2,),(3,),(4,)])
    from itertools import combinations_with_replacement
    stamps = (list(s) for n in range(8) for s in combinations_with_replacement([0,1,3,6,9],n))
    yield make('timecards',
        Module(durations,'stamps',
               'A nondecreasing list of minute stamps alternates clock in and clock out. Return '
               'durations in order, including zero durations. Ignore an unpaired final clock in.',
               '[stamps[i]-stamps[i-1] for i in range(1,len(stamps))]'),
        Module(longest_shift,'minutes, cap',
               'Return the largest count of consecutive durations whose sum is at most cap. '
               'Durations and cap are nonnegative. Return 0 if none fit.',
               'sum(v <= cap for v in minutes)'),
        ([0,3,4,6,8,9,10],3), stamps, vectors([0,1,3,6],4), [(0,),(2,),(5,),(8,)])


BANK = {job['name']: (job,modules,pipeline,groups) for job,modules,pipeline,groups in cases()}


def freeze():
    return dict(prompts=digest([job for job,*_ in BANK.values()]),
                checks=digest({name:item[-1] for name,item in BANK.items()}))


def verify():
    if freeze() != json.loads(Path(__file__).with_name('held.json').read_text()):
        raise ValueError('Confirmation tasks changed')
