"""Round 19 fixtures checked against handwritten broken and corrected expressions."""
import ast
import inspect
import json
import textwrap
import unittest

from quality.round19.logic import TASKS


class Fixed:
    def current_total(rows):
        return sum(max(0, amount) for key, amount in dict(rows).items())

    def packing_span(s, order):
        return min((j-i for i in range(len(s)) for j in range(i+1, len(s)+1) if all(s[i:j].count(c) >= order.count(c) for c in order)), default=-1)

    def delayed_peak(xs, k):
        return max([0]+[sum(xs[i:j]) for i in range(len(xs)) for j in range(i+2, min(i+k, len(xs))+1) if xs[i] < 0])

    def field_key(s):
        return ''.join(('_' if i and c != c.lower() and (s[i-1] != s[i-1].upper() or s[i+1:i+2] != s[i+1:i+2].upper()) else '')+c.lower() for i, c in enumerate(s))

    def expand_at(code, pos):
        return next((code[i+1] for i in range(0, len(code), 2) if sum(map(int, code[:i+1:2])) > pos), '')

    def reject_at(s, limit):
        return next((i for i in range(len(s)) if not 0 <= s[:i+1].count('(')-s[:i+1].count(')') <= limit), -1)

    def evicted_hits(keys, slots):
        return sum(len(set(keys[j+1:i])) >= slots for i, k in enumerate(keys) for j in range(i) if keys[j] == k and k not in keys[j+1:i])

    def premium_hours(hours, limit):
        return sum(max(0, sum(hours[i:i+7])-limit) for i in range(0, len(hours), 7))

    def right_cuts(lengths):
        return sum(a*a+b*b == c*c for i, a in enumerate(sorted(lengths)) for j, b in enumerate(sorted(lengths)[i+1:], i+1) for c in sorted(lengths)[j+1:])

    def bad_blocks(grid):
        return sum((a+b+c+d).count('X') == 3 for top, bot in zip(grid, grid[1:]) for a, b, c, d in zip(top, top[1:], bot, bot[1:]))

    def zigzag(xs):
        return max((j-i for i in range(len(xs)) for j in range(i+1, len(xs)+1) if xs[i] and all(a*b < 0 for a,b in zip(xs[i:j], xs[i+1:j]))), default=0)

    def billed_days(start, end, closures):
        return sum(day % 7 < 5 and day not in closures for day in range(start+1, end+1))

    def equal_load(log):
        return sum(log[i:j].count('R') == log[i:j].count('W') > 0 for i in range(len(log)) for j in range(i+1, len(log)+1))

    def dial_cost(digits):
        return sum(min((int(a)-int(b)) % 10, (int(b)-int(a)) % 10) for a,b in zip('0'+digits, digits))

    def clearing_price(bids, reserve):
        return sorted([max(b for k,b in bids if k == key) for key in {k for k,b in bids if b >= reserve}]+[reserve,0])[-2] if any(b >= reserve for k,b in bids) else 0

    def common_tail(paths):
        return max((i for i in range(1, min(map(len, paths), default=0)+1) if len({s[-i:].lower() for s in paths}) == 1), default=0)


class Broken:
    def current_total(rows):
        return sum(max(0, amount) for key, amount in rows)

    def packing_span(s, order):
        return min((j-i for i in range(len(s)) for j in range(i+1, len(s)+1) if set(order) <= set(s[i:j])), default=-1)

    def delayed_peak(xs, k):
        return max([0]+[sum(xs[i:i+k]) for i in range(len(xs)) if xs[i] < 0])

    def field_key(s):
        return ''.join(('_' if i and c != c.lower() else '')+c.lower() for i, c in enumerate(s))

    def expand_at(code, pos):
        return code[1::2][pos:pos+1]

    def reject_at(s, limit):
        return next((i for i in range(len(s)) if s[:i+1].count('(') > limit), -1)

    def evicted_hits(keys, slots):
        return sum(k in keys[:i] and k not in keys[max(0, i-slots):i] for i, k in enumerate(keys))

    def premium_hours(hours, limit):
        return max(0, sum(hours)-limit*((len(hours)+6)//7))

    def right_cuts(lengths):
        return sum(a*a+b*b == c*c for a,b,c in zip(lengths, lengths[1:], lengths[2:]))

    def bad_blocks(grid):
        return sum((a+b+c+d).count('X') >= 3 for top, bot in zip(grid, grid[1:]) for a, b, c, d in zip(top, top[1:], bot, bot[1:]))

    def zigzag(xs):
        return 1 + sum(a*b < 0 for a,b in zip(xs, xs[1:])) if xs else 0

    def billed_days(start, end, closures):
        return sum(day % 7 < 5 for day in range(start+1, end+1)) - len(closures)

    def equal_load(log):
        return sum(log[:i].count('R') == log[:i].count('W') for i in range(1, len(log)+1))

    def dial_cost(digits):
        return sum(abs(int(a)-int(b)) for a,b in zip('0'+digits, digits))

    def clearing_price(bids, reserve):
        return sorted([b for k,b in bids if b >= reserve]+[reserve,0])[-2] if bids else 0

    def common_tail(paths):
        return min(map(len, paths), default=0) if len({s[-1:].lower() for s in paths}) == 1 else 0


class LogicBankTests(unittest.TestCase):
    def test_logic_bank(self):
        self.assertEqual(len(TASKS), 16)
        self.assertEqual(len(set(t[0] for t in TASKS)), 16)
        for name, params, spec, broken, visible, hidden in TASKS:
            with self.subTest(name=name):
                good = getattr(Fixed, name)
                bad = getattr(Broken, name)
                self.assertTrue(spec.strip())
                self.assertEqual(len(visible), 2)
                self.assertGreaterEqual(len(hidden), 6)
                for func in (good, bad):
                    self.assertEqual(str(inspect.signature(func)), f'({params})')
                    tree = ast.parse(textwrap.dedent(inspect.getsource(func)))
                    statement, = tree.body[0].body
                    self.assertIsInstance(statement, ast.Return)
                    self.assertFalse(any(isinstance(node, (ast.Lambda, ast.NamedExpr)) for node in ast.walk(tree)))
                self.assertEqual(ast.dump(statement.value), ast.dump(ast.parse(broken, mode='eval').body))
                seen = set()
                for cases in (visible, hidden):
                    failures = 0
                    for args, expected in cases:
                        key = json.dumps(args, allow_nan=False)
                        self.assertEqual(json.loads(key), args)
                        self.assertNotIn(key, seen)
                        seen.add(key)
                        self.assertIsInstance(args, list)
                        self.assertIn(type(expected), (int, bool, str))
                        actual = good(*args)
                        self.assertIs(type(actual), type(expected))
                        self.assertEqual(actual, expected, args)
                        wrong = bad(*args)
                        failures += type(wrong) is not type(expected) or wrong != expected
                        self.assertEqual(json.dumps(args), key)
                    self.assertGreaterEqual(failures, 2 if cases is visible else 1)
