"""Separate confirmation inputs after the first two frozen banks."""
from copy import deepcopy
from functools import lru_cache
import json
from math import ceil
from pathlib import Path

from . import PARTS, _grade
from .fixture import build
from .projects import Case, Module, digest


def service_waits(rows):
    queue = sorted(rows,key=lambda row:row[0])
    # A customer may still be delayed by any contiguous suffix of earlier work.
    return [max(queue[j][0]+sum(d for _,d in queue[j:i])-start for j in range(i+1))
            for i,(start,_) in enumerate(queue)]


def wait_percentile(waits, percent):
    if not waits or not percent:
        return 0
    rank = ceil(percent*len(waits)/100)
    return min(value for value in waits if sum(other<=value for other in waits)>=rank)


def group_sizes(rows):
    return [sum(n for code,n in rows if code==key) for key in dict.fromkeys(code for code,_ in rows)]


def departures(groups, limit):
    # Exhaustively enumerate pairings, including a solo boat for the first group.
    if not groups:
        return 0
    if max(groups)>limit:
        return -1
    first,*others = groups
    options = [others] + [others[:i]+others[i+1:] for i,n in enumerate(others) if first+n<=limit]
    return 1+min(departures(rest,limit) for rest in options)


CASES = (
    Case('helpdesk', 'Help desk waiting times', ('arrival','duration'), 'percent',
         Module(service_waits, 'rows',
                'The single desk opens at minute zero. Each row is [arrival minute, service duration]. '
                'Both are nonnegative. Process customers by ascending arrival, preserving input order '
                'for ties. Start each service as soon as the desk is free and the customer is present. '
                'Return the time each customer waited before starting service, in service order.',
                '[max(0, duration - arrival) for arrival, duration in rows]'),
         Module(wait_percentile, 'waits, percent',
                'For nonempty waits and a positive whole percent up to 100, use nearest rank. '
                'The rank is the ceiling of percent times the number of waits divided by 100. '
                'Return the wait at that one-based rank in ascending order, counting duplicates. '
                'Return zero for an empty list or zero percent.',
                'sum(waits) * percent // 100'),
         ([[4,1],[1,5],[1,2],[10,3]],75),
         ([0,2],[1,3],[1,0],[4,2],[0,5]), (0,1,4,8), (0,25,60,95,100)),
    Case('ferry', 'Ferry boarding groups', ('group','people'), 'limit',
         Module(group_sizes, 'rows',
                'Each row is [group ID, number of people]. IDs and counts are positive. Several '
                'bookings can belong to one group. Return a list of total people per group in '
                'order of the first appearance of each ID. Preserve ties in the totals.',
                '[people for code, people in rows]'),
         Module(departures, 'groups, limit',
                'A boat can take at most two groups and no more than limit people in total. '
                'Groups may be rearranged but never split. Return the minimum number of boat '
                'departures. Return -1 if anyone cannot be carried, and zero for no groups.',
                '(sum(groups) + limit - 1) // limit'),
         ([[4,1],[1,4],[3,3],[4,1],[5,2]],6),
         ([2,1],[1,4],[3,2],[2,3],[4,5]), (1,2,4,6), (2,5,6,10)),
)


@lru_cache(maxsize=1)
def _bank():
    return {case.name:(case,build(case,invalid_row=condition),case.checks())
            for case,condition in zip(CASES,('min(row) < 0','min(row) <= 0'),strict=True)}


def freeze():
    return dict(tasks=digest([job for _,job,_ in _bank().values()]),
                checks=digest({name:checks for name,(_,_,checks) in _bank().items()}))


def verified():
    if freeze() != json.loads(Path(__file__).with_name('fresh.json').read_text()):
        raise ValueError('Unexpected confirmation inputs or checks')
    return _bank()


def tasks():
    return [deepcopy(job) for _,job,_ in verified().values()]


def counts():
    return {name:dict(zip(PARTS,map(len,checks),strict=True))
            for name,(_,_,checks) in verified().items()}


def grade(name, files):
    """Only for manually reviewed synthetic patches."""
    return _grade(verified()[name],files)
