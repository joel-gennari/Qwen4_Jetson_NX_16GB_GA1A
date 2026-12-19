"""Three new production rules on the existing synthetic paired-edit harness."""
from functools import lru_cache
from pathlib import Path
import json
from quality.ista136.projects import Case, Module, digest
from quality.ista136.fixture import build
from quality.ista131.bundle import tasks
from jetson.ista136.bundle import revision


def sample_peaks(rows):
    return [max(v for t,v in rows if t==minute) for minute in sorted({t for t,_ in rows})]


def longest_alarm(values, threshold):
    return max((j-i for i in range(len(values)) for j in range(i+1,len(values)+1)
                if min(values[i:j])>=threshold), default=0)


def shelf_lives(rows):
    return sorted(end-start for start,end in rows if end>start)


def kit_count(lives, limit):
    return sum(n-i>=limit for n in lives for i in range(0,n,limit))


def ballot_points(rows):
    return [sum(v for k,v in rows if k==key) for key in sorted({k for k,_ in rows})]


def podium(points, places):
    return sum(v for v in points if len({p for p in points if p>v})<places)


CASES = (
    Case('alarms','Sensor alerts',('minute','reading'),'threshold',
         Module(sample_peaks,'rows','Each row is [minute, reading]. Keep the maximum reading at each distinct minute. Return those readings in ascending minute order. Omit missing minutes.', '[v for t, v in rows]'),
         Module(longest_alarm,'values, threshold','Return the length of the longest consecutive run of readings at or above threshold in the supplied list. Return zero when none qualify.', 'sum(v > threshold for v in values)'),
         ([[5,6],[2,3],[4,1],[2,8],[1,5]],5), ([3,1],[1,4],[3,6],[2,4],[4,0]), (0,2,4,5), (0,2,4,6)),
    Case('reagents','Sealed reagent kits',('opened','expires'),'limit',
         Module(shelf_lives,'rows','Each row is [first usable day, expiry day]. The expiry day is excluded. Return positive usable durations only, in ascending order including duplicates. Discard expired lots.', '[end - start + 1 for start, end in rows]'),
         Module(kit_count,'lives, limit','Each lot supplies one unit per usable day. Each kit needs exactly limit units from the same lot. Return the maximum total complete kits without pooling remainders. Limit is positive.', 'sum(lives) // limit'),
         ([[0,8],[5,4],[1,6],[9,9]],3), ([1,5],[0,7],[2,1],[1,1],[4,8]), (1,2,4,7), (1,2,3,6)),
    Case('ballots','Club ballot awards',('club','points'),'places',
         Module(ballot_points,'rows','Rows are [club ID, points]. Sum points per club, including zero totals. Return totals ordered by ascending club ID, preserving duplicate totals.', '[v for k, v in rows]'),
         Module(podium,'points, places','Return the sum of all entries belonging to the highest places DISTINCT point totals. Include every tie at each selected level. Return zero for zero places or empty input.', 'sum(sorted(points, reverse=True)[:places])'),
         ([[3,7],[1,3],[2,7],[1,2],[5,1]],2), ([2,3],[1,5],[2,2],[4,0],[3,2]), (0,2,3,5), (0,1,2,4)),
)


@lru_cache
def bank():
    return {c.name:(c,build(c,invalid_row='min(row) < 0'),c.checks()) for c in CASES}


def requests():
    short = [dict(name=j['name'],prompt=j['prompt'],budget=512) for j in tasks()]
    pairs = [dict(name=j['name'],prompt=j['prompt'],budget=4096)
             for j in revision([v[1] for v in bank().values()])]
    return [short[i::3]+[pairs[i]] for i in range(3)]


def freeze():
    return dict(requests=digest(requests()),checks=digest({n:v[2] for n,v in bank().items()}))


def verified():
    if freeze()!=json.loads(Path(__file__).with_name('freeze.json').read_text()):
        raise ValueError('Changed tasks or checks')
    return requests()
