"""Verify the frozen examples against handwritten single-expression implementations."""
import ast
import inspect
import json
import textwrap
import unittest


class Fixed:
    def pickup(times, now, grace):
        return min(((abs(t-now), -t) for t in times if t >= now-grace), default=(0, 1))[1] * -1

    def surge(xs, k):
        return max(((sum(xs[i:i+k]), i) for i in range(len(xs)-k+1)), default=(0, -1))[1]

    def mirror_units(text):
        return len({text[i:j] for i in range(len(text)) for j in range(i+2, len(text)+1) if text[i:j] == text[i:j][::-1]})

    def ring_peaks(xs):
        return sum(xs[i-1] < x > xs[(i+1) % len(xs)] for i, x in enumerate(xs))

    def demand(events, span):
        return max((sum(t <= u < t+span for u in events) for t in events), default=0)

    def paired_stock(left, right):
        return sum(min(left.count(x), right.count(x)) for x in set(left))

    def popular_port(ports):
        return max(((ports.count(p), -ports.index(p), p) for p in ports if p > 0), default=(0, 0, -1))[2]

    def shift_code(source, target):
        return next((i for i in range(len(source)+1) if source[i:]+source[:i] == target), -1)

    def spelling_runs(text):
        return ''.join(c.lower() for i, c in enumerate(text) if i == 0 or c.lower() != text[i-1].lower())

    def rename_cost(a, b):
        return len(a)+len(b)-2*max(i for i in range(min(len(a),len(b))+1) if a[:i] == b[:i])

    def unload(loads, cap):
        return max((j-i for i in range(len(loads)) for j in range(i+1, len(loads)+1) if sum(loads[i:j]) <= cap), default=0)

    def free_hours(shifts, n):
        return sum(not any(a <= i < b for a, b in shifts) for i in range(n))

    def project_rank(scores, score):
        return 1+len({x for x in scores if x > score and x >= 0})

    def shortfall(prices, gap):
        return max([0]+[a-b for i, a in enumerate(prices) for b in prices[i+gap:]])

    def address_gap(houses):
        return min((y-x for x in houses for y in houses if y > x), default=-1)

    def labels_used(labels, limit):
        return ','.join({x.lower(): 1 for x in labels if 0 < len(x) <= limit})

    def checksum(code):
        return (-sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(code)))) % 10

    def grid_route(path):
        return sum(abs(path.count(c)-path.count(d)) for c, d in ('NS', 'EW'))

    def packet_pairs(seq, goal):
        return sum(a+b == goal for i, a in enumerate(seq) for b in seq[i+2:])

    def merge_label(a, b):
        return a+b[max(i for i in range(min(len(a),len(b))+1) if a[len(a)-i:] == b[:i]):]

    def lane_balance(xs):
        return min(((abs(sum(xs[:i])-sum(xs[i:])), i) for i in range(1, len(xs))), default=(0, -1))[1]

    def jump_distance(xs):
        return max((j-i for i, a in enumerate(xs) for j, b in enumerate(xs) if b > a and j > i), default=0)

    def parse_mask(text):
        return sum(1 << i for i, c in enumerate(text[::-1]) if c in 'Yy1')

    def route_count(s, k):
        return len({s[i:i+k] for i in range(len(s)-k+1) if len(set(s[i:i+k])) == k})


class Broken:
    def pickup(times, now, grace):
        return min((t for t in times if t >= now-grace), default=-1)

    def surge(xs, k):
        return xs.index(max(xs)) if xs else -1

    def mirror_units(text):
        return sum(text[i:i+2] == text[i:i+2][::-1] for i in range(len(text)-1))

    def ring_peaks(xs):
        return sum(a < b > c for a, b, c in zip(xs, xs[1:], xs[2:]))

    def demand(events, span):
        return max((sum(t <= u <= t+span for u in set(events)) for t in events), default=0)

    def paired_stock(left, right):
        return len(set(left) & set(right))

    def popular_port(ports):
        return max((p for p in ports if p > 0), default=-1)

    def shift_code(source, target):
        return (source+source).find(target)

    def spelling_runs(text):
        return ''.join({x: 1 for x in text.lower()})

    def rename_cost(a, b):
        return abs(len(a)-len(b))+sum(x != y for x, y in zip(a, b))

    def unload(loads, cap):
        return sum(x <= cap for x in loads)

    def free_hours(shifts, n):
        return max(0, n-sum(b-a for a, b in shifts))

    def project_rank(scores, score):
        return 1+sum(x > score for x in scores)

    def shortfall(prices, gap):
        return max(prices, default=0)-min(prices, default=0)

    def address_gap(houses):
        return min((abs(y-x) for x, y in zip(houses, houses[1:])), default=-1)

    def labels_used(labels, limit):
        return ','.join(sorted(set(x.lower() for x in labels if len(x) <= limit)))

    def checksum(code):
        return (10-sum(map(int, code))) % 10

    def grid_route(path):
        return abs(path.count('N')+path.count('E')-path.count('S')-path.count('W'))

    def packet_pairs(seq, goal):
        return sum(goal-x in seq for x in seq)//2

    def merge_label(a, b):
        return a+b[1:] if a.endswith(b[:1]) else a+b

    def lane_balance(xs):
        return len(xs)//2

    def jump_distance(xs):
        return sum(a < b for a, b in zip(xs, xs[1:]))

    def parse_mask(text):
        return sum(1 << i for i, c in enumerate(text) if c == 'Y')

    def route_count(s, k):
        return len({s[i:i+k] for i in range(len(s)-k+1)})


class ComplexRepairTests(unittest.TestCase):
    def test_complexity_bank(self):
        from quality.repair18.complexity import TASKS
        self.assertEqual(len(TASKS), 24)
        self.assertEqual(len({task[0] for task in TASKS}), 24)
        for name, params, spec, broken, examples, hidden in TASKS:
            with self.subTest(task=name):
                self.assertTrue(spec.strip())
                self.assertEqual(len(examples), 2)
                self.assertGreaterEqual(len(hidden), 6)
                good, bad = getattr(Fixed, name), getattr(Broken, name)
                for fn in (good, bad):
                    self.assertEqual(str(inspect.signature(fn)), f"({params})")
                    tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
                    statement, = tree.body[0].body
                    self.assertIsInstance(statement, ast.Return)
                    self.assertFalse(any(isinstance(n, (ast.NamedExpr, ast.Lambda)) for n in ast.walk(tree)))
                self.assertEqual(ast.dump(statement.value), ast.dump(ast.parse(broken, mode="eval").body))
                seen = set()
                for cases in (examples, hidden):
                    failures = 0
                    for args, expected in cases:
                        key = json.dumps(args, allow_nan=False)
                        self.assertEqual(json.loads(key), args)
                        self.assertNotIn(key, seen)
                        seen.add(key)
                        self.assertIsInstance(args, list)
                        self.assertIn(type(expected), (int, bool, str))
                        got = good(*args)
                        self.assertIs(type(got), type(expected))
                        self.assertEqual(got, expected, args)
                        wrong = bad(*args)
                        failures += type(wrong) is not type(expected) or wrong != expected
                        self.assertEqual(json.dumps(args), key)
                    self.assertGreaterEqual(failures, 2 if cases is examples else 1)


if __name__ == "__main__":
    unittest.main()
