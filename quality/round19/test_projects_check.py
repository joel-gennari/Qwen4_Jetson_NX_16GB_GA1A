"""Handwritten references for the independent two-file replication bank."""
import ast
import inspect
import json
import textwrap
import unittest

from quality.round19.projects_check import TASKS


class Fixed:
    def preferred_lane(loads):
        return max(((v, i) for i, v in enumerate(loads) if v > 0), default=(0, -1))[1]

    def reroute(lane, count, closed):
        return next(((lane+k) % count for k in range(count) if (lane+k) % count not in closed), -1) if lane >= 0 else -1

    def outage_minutes(intervals, end):
        return len({t for a, b in intervals for t in range(max(a, 0), min(b, end))})

    def service_credit(minutes, cap):
        return min(cap, 5 * (max(0, minutes-30) // 15))

    def host_key(authority):
        return authority.split(':')[0].lower().strip('.')

    def region(host, rules):
        return max((k for k in rules if host == k or host.endswith('.'+k)), key=len, default='')

    def slug(title):
        return '-'.join(''.join(c.lower() if c.isalpha() or c.isdigit() else ' ' for c in title).split()) or 'item'

    def unused_key(base, used):
        return base if base not in used else next(base+'-'+str(i) for i in range(2, len(used)+3) if base+'-'+str(i) not in used)

    def panel_total(marks):
        return sum(sorted(marks)[1:-1]) if len(marks) >= 3 else sum(marks)

    def final_place(total, peers):
        return 1 + len({v for v in peers if v > total})

    def hot_run(values, limit):
        return max(map(len, ''.join('x' if v >= limit else '.' for v in values).split('.')))

    def alert_count(length, delay, repeat):
        return 0 if length < delay else 1 + (length-delay)//repeat

    def ink_width(row):
        return len(row.strip('.'))

    def right_edge(width, unit):
        return (-width % unit + 1) // 2

    def segments(route):
        return len({(min(a,b), max(a,b)) for a, b in zip(route, route[1:]) if a != b})

    def trip_cost(legs, child):
        return (3*min(legs, 3)+max(0,legs-3)) // (2 if child else 1)

    def percentile(samples):
        return next((x[(9*len(x)-1)//10] for x in [sorted(v for v in samples if v >= 0)] if x), -1)

    def memory_class(value, sizes):
        return min((s for s in sizes if s >= value), default=-1) if value >= 0 else -1

    def eligible_cost(lines):
        return sum(price*qty for price, qty in lines if qty > 0 and price > 0)

    def loyalty_points(cost, thresholds):
        return max((bonus for minimum, bonus in thresholds if cost >= minimum), default=0)

    def path_span(moves):
        return max(sum(moves[:i]) for i in range(len(moves)+1)) - min(sum(moves[:i]) for i in range(len(moves)+1)) + 1

    def tile_total(span, side):
        return 1 + max(0, span-2)//(side-1)

    def next_gap(ids):
        return next(i for i in range(1, len(ids)+2) if i not in ids)

    def shard_slot(identifier, count, stride):
        return (identifier - 1)*stride % count + 1


class Broken:
    def preferred_lane(loads):
        return loads.index(max(loads)) if loads else -1

    def reroute(lane, count, closed):
        return lane if lane not in closed else -1

    def outage_minutes(intervals, end):
        return sum(b-a for a, b in intervals)

    def service_credit(minutes, cap):
        return min(cap, 5*(minutes//15))

    def host_key(authority):
        return authority.lower()

    def region(host, rules):
        return next((k for k in rules if host.endswith(k)), '')

    def slug(title):
        return '-'.join(title.lower().split())

    def unused_key(base, used):
        return base if base not in used else base+'-'+str(len(used)+1)

    def panel_total(marks):
        return sum(x for x in marks if min(marks) < x < max(marks))

    def final_place(total, peers):
        return 1 + sum(v >= total for v in peers)

    def hot_run(values, limit):
        return sum(v > limit for v in values)

    def alert_count(length, delay, repeat):
        return max(0, (length-delay)//repeat)

    def ink_width(row):
        return row.count('#')

    def right_edge(width, unit):
        return (unit-width%unit)//2

    def segments(route):
        return len(set(zip(route,route[1:])))

    def trip_cost(legs, child):
        return (3*legs)//(2 if child else 1)

    def percentile(samples):
        return sorted(samples)[9*len(samples)//10] if samples else -1

    def memory_class(value, sizes):
        return next((s for s in sizes if s > value), -1)

    def eligible_cost(lines):
        return sum(price*qty for price, qty in lines)

    def loyalty_points(cost, thresholds):
        return sum(bonus for minimum, bonus in thresholds if cost > minimum)

    def path_span(moves):
        return abs(sum(moves)) + 1

    def tile_total(span, side):
        return (span+side-1)//side

    def next_gap(ids):
        return max(ids, default=0)+1

    def shard_slot(identifier, count, stride):
        return identifier*stride % count + 1


class Caller:
    def parcel_lane(preferred_lane, reroute, loads, closed):
        return reroute(preferred_lane(loads), len(loads), closed)

    def sla_statement(outage_minutes, service_credit, intervals, end, cap):
        return service_credit(outage_minutes(intervals, end), cap)

    def edge_rule(host_key, region, authority, rules):
        return region(host_key(authority), rules)

    def article_key(slug, unused_key, title, used):
        return unused_key(slug(title), used)

    def dive_results(panel_total, final_place, marks, peers):
        return final_place(panel_total(marks), peers)

    def heat_monitor(hot_run, alert_count, values, limit, delay, repeat):
        return alert_count(hot_run(values, limit), delay, repeat)

    def glyph_padding(ink_width, right_edge, row, unit):
        return right_edge(ink_width(row), unit)

    def rail_fare(segments, trip_cost, route, child):
        return trip_cost(segments(route), child)

    def autoscale(percentile, memory_class, samples, sizes):
        return memory_class(percentile(samples), sizes)

    def reward_tier(eligible_cost, loyalty_points, lines, thresholds):
        return loyalty_points(eligible_cost(lines), thresholds)

    def map_tiles(path_span, tile_total, moves, side):
        return tile_total(path_span(moves), side)

    def partition_key(next_gap, shard_slot, ids, count, stride):
        return shard_slot(next_gap(ids), count, stride)


class IndependentProjectFixtures(unittest.TestCase):
    def check_signature(self, function, params, expression=None):
        self.assertEqual(str(inspect.signature(function)), f'({params})')
        node = ast.parse(textwrap.dedent(inspect.getsource(function))).body[0]
        self.assertEqual(len(node.body), 1)
        self.assertIsInstance(node.body[0], ast.Return)
        if expression:
            self.assertEqual(ast.dump(node.body[0].value), ast.dump(ast.parse(expression, mode='eval').body))

    def check_cases(self, visible, hidden, good, bad, params):
        self.assertEqual(len(visible), 2)
        self.assertGreaterEqual(len(hidden), 4)
        seen = set()
        for cases in (visible, hidden):
            failed = [0] * len(bad)
            for args, expected in cases:
                before = json.dumps(args, allow_nan=False)
                self.assertEqual(json.loads(before), args)
                self.assertNotIn(before, seen)
                seen.add(before)
                self.assertIsInstance(args, list)
                self.assertEqual(len(args), len(params.split(', ')))
                self.assertIn(type(expected), (int, bool, str))
                actual = good(*args)
                self.assertIs(type(actual), type(expected))
                self.assertEqual(actual, expected, args)
                for i, fn in enumerate(bad):
                    wrong = fn(*args)
                    failed[i] += type(wrong) is not type(expected) or wrong != expected
                self.assertEqual(json.dumps(args), before)
            self.assertTrue(all(failed), (failed, cases))
            if cases is hidden:
                self.assertLess(failed[0], len(cases), 'Need a regression check')

    def test_two_module_issues(self):
        self.assertEqual(len(TASKS), 12)
        self.assertEqual(len({t[0] for t in TASKS}), 12)
        self.assertEqual(len({f[0] for t in TASKS for f in t[2:4]}), 24)
        for project, issue, first, second, caller in TASKS:
            for name, params, spec, broken, visible, hidden in (first, second):
                with self.subTest(project=project, file=name):
                    self.assertTrue(issue and spec)
                    good, bad = getattr(Fixed, name), getattr(Broken, name)
                    self.check_signature(good, params)
                    self.check_signature(bad, params, broken)
                    self.check_cases(visible, hidden, good, [bad], params)
            with self.subTest(project=project, file='caller'):
                params, expr, visible, hidden = caller
                run = getattr(Caller, project)
                self.check_signature(run, f'{first[0]}, {second[0]}, {params}', expr)
                good1, bad1 = getattr(Fixed, first[0]), getattr(Broken, first[0])
                good2, bad2 = getattr(Fixed, second[0]), getattr(Broken, second[0])
                self.check_cases(visible, hidden, lambda *a: run(good1, good2, *a),
                                 [lambda *a: run(bad1, bad2, *a), lambda *a: run(good1, bad2, *a),
                                  lambda *a: run(bad1, good2, *a)], params)
