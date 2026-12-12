"""Check the independent multi-rule examples and edge cases against handwritten functions."""
import ast
import inspect
import json
import textwrap
import unittest


class Fixed:
    def snooze(times, now, interval):
        return min((t + max(0, (now - t) // interval + 1) * interval for t in times), default=-1)

    def shortest_motif(s):
        return next((n for n in range(1, len(s)) if s[:n] * (len(s) // n) == s), 0)

    def fuel_depot(stops, distance, fuel):
        return next((i for i, x in enumerate(stops) if x <= fuel and distance - x <= fuel), -1)

    def play_time(plays, gap):
        return sum(min(b - a, gap) for a, b in zip(plays, plays[1:])) + (gap if plays else 0)

    def noisy_reads(xs, delta):
        return sum(abs(x - a) > delta and abs(x - b) > delta and abs(a - b) <= delta for a, x, b in zip(xs, xs[1:], xs[2:]))

    def dock_count(pairs):
        return sum(a < d and c < b for i, (a, b) in enumerate(pairs) for c, d in pairs[i+1:])

    def join_id(text):
        return ''.join(c for i, c in enumerate(text) if c != '-' or i == 0 or text[i-1] == '-')

    def board_vote(groups):
        return sum(1 if row.count('Y') > row.count('N') else -1 if row.count('N') > row.count('Y') else 0 for row in groups)

    def passed_count(rows):
        return sum(max(v for k, v in rows if k == name) >= 60 for name in {k for k, v in rows if v >= 0})

    def coupon_total(prices):
        return sum(prices) - sum(sorted(prices, reverse=True)[2::3])

    def roster_order(names):
        return ','.join(x for i, x in enumerate(names) if x and x not in names[i+1:])

    def switch_count(readings):
        return sum(a * b < 0 for a, b in zip([x for x in readings if x], [x for x in readings if x][1:]))

    def carry_sum(xs, size):
        return sum((sum(xs[:i]) % size + x) // size for i, x in enumerate(xs) if x >= 0)

    def ridge_width(heights):
        return max((j-i for i in range(len(heights)) for j in range(i+1, len(heights)+1) if len(set(heights[i:j])) == 1), default=0)

    def erasure_gap(ids):
        return sum(b - a - 1 for a, b in zip(sorted(set(ids)), sorted(set(ids))[1:]) if b - a > 2)

    def invite_pairs(ages, gap):
        return sum(0 < abs(a - b) <= gap for i, a in enumerate(ages) for b in ages[i+1:])

    def match_prefix(keys, text):
        return max((k for k in keys if text == k or text.startswith(k + '/')), key=len, default='')

    def recycle_bins(levels):
        return min((i for i, x in enumerate(levels) if x > 0 and all(x < y for y in levels[i+1:])), default=-1)

    def ribbon_cut(lengths, count):
        return max((n for n in range(1, max(lengths, default=0)+1) if sum(x // n for x in lengths) >= count), default=0)

    def onset(samples, threshold, run):
        return next((i for i in range(len(samples)-run+1) if min(samples[i:i+run]) >= threshold), -1)

    def book_index(s):
        return sum((i+1)*ord(c) for i, c in enumerate(''.join(s.upper().split()))) % 97

    def floor_signals(steps):
        return sum(sum(steps[:i]) == 0 and steps[i-1] != 0 for i in range(1, len(steps)+1))

    def tile_hits(pattern, text):
        return sum(all(a == '?' or a == b for a, b in zip(pattern, text[i:])) for i in range(len(text)-len(pattern)+1))

    def right_margin(rows, width):
        return sum((width - len(row) % width) % width for row in rows)


class Broken:
    def snooze(times, now, interval):
        return min((t for t in times if t > now), default=-1)

    def shortest_motif(s):
        return next((i for i in range(1, len(s)) if s[i:] == s[:-i]), 0)

    def fuel_depot(stops, distance, fuel):
        return next((i for i, x in enumerate(stops) if x <= fuel), -1)

    def play_time(plays, gap):
        return len(plays) * gap

    def noisy_reads(xs, delta):
        return sum(abs(x - a) > delta for a, x in zip(xs, xs[1:]))

    def dock_count(pairs):
        return sum(c <= b for (a, b), (c, d) in zip(sorted(pairs), sorted(pairs)[1:]))

    def join_id(text):
        return ''.join(text.split('-'))

    def board_vote(groups):
        return sum(row.count('Y') - row.count('N') for row in groups)

    def passed_count(rows):
        return sum(v >= 60 for k, v in rows)

    def coupon_total(prices):
        return sum(prices) - sum(sorted(prices)[:len(prices)//3])

    def roster_order(names):
        return ','.join({x: 1 for x in names if x})

    def switch_count(readings):
        return sum(a*b < 0 for a, b in zip(readings, readings[1:]))

    def carry_sum(xs, size):
        return sum(xs) // size

    def ridge_width(heights):
        return max((heights.count(x) for x in heights), default=0)

    def erasure_gap(ids):
        return max(ids, default=0) - min(ids, default=0) + 1 - len(ids)

    def invite_pairs(ages, gap):
        return sum(abs(a-b) <= gap for a, b in zip(ages, ages[1:]))

    def match_prefix(keys, text):
        return max((k for k in keys if text.startswith(k)), key=len, default='')

    def recycle_bins(levels):
        return levels.index(min(levels)) if levels else -1

    def ribbon_cut(lengths, count):
        return sum(lengths) // count

    def onset(samples, threshold, run):
        return next((i for i, x in enumerate(samples) if x >= threshold), -1)

    def book_index(s):
        return sum((i+1)*ord(c.upper()) for i, c in enumerate(s) if c.strip()) % 97

    def floor_signals(steps):
        return sum(sum(steps[:i]) == 0 for i in range(1, len(steps)+1))

    def tile_hits(pattern, text):
        return text.count(pattern)

    def right_margin(rows, width):
        return sum(width - len(row) % width for row in rows)
class IndependentReplicationTests(unittest.TestCase):
    def test_replication_bank(self):
        from quality.repair18.replication import TASKS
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
