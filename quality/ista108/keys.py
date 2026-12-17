"""Offline keys, never bundled with the inference client."""
from itertools import combinations, permutations, product
from fractions import Fraction


def routes(position=0, last=1, costs=()):
    prices = (0,5,2,7,4,9,1,8,2,6)
    if position == 9:
        yield sum(costs)-max(costs[:-1])
    for jump in (1,3):
        if jump == last == 3 or position+jump > 9:
            continue
        yield from routes(position+jump,jump,costs+(prices[position+jump],))


def keys():
    tickets = [sum(p) for p in product(range(1,7),repeat=2) if max(p)>=5]
    rack = sum(p.index('J')<p.index('M') and p.index('K') == p.index('N')+1 and
               abs(p.index('L')-p.index('P'))==3 for p in permutations('JKLMNP'))
    beads = sum(s.count('C')==2 and all(a!=b for a,b in zip(s,s[1:]+s[:1]))
                for s in product('ABC',repeat=7))
    locks = sum(sum(s)%2==0 and all(a+1<b for a,b in zip(s,s[1:]))
                for s in combinations(range(1,11),4))
    return dict(splice='B',streak='D',cache='A',boundary='C',mean='24',dye='36',taxi='60',
                tickets=str(Fraction(tickets.count(9),len(tickets)).denominator),
                rack=str(rack),ferry=str(min(routes())),beads=str(beads),locks=str(locks))


def reserved():
    relay = sum(p.index('G')<p.index('I') and p.index('U')==p.index('H')+1 and
                all(abs(p.index('J')-p.index(x))>1 for x in 'GI') for p in permutations('GHIJKU'))
    plates = sum(sum(s)%4==0 and all(a+1<b for a,b in zip(s,s[1:]))
                 for s in combinations(range(2,13),3))
    return dict(suffix='B',quota='30',relay=str(relay),window='D',marbles='3',plates=str(plates))
