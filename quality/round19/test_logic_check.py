"""Handwritten implementations for the independent reasoning bank."""
import ast
import inspect
import json
import textwrap
import unittest

from quality.round19.logic_check import TASKS


class Fixed:
    def rain_units(bars):
        return sum(min(max(bars[:i+1]), max(bars[i:])) - x for i, x in enumerate(bars))

    def csv_width(line):
        return 1 + sum(c == ',' and line[:i].count('"') % 2 == 0 for i, c in enumerate(line))

    def newer(build, base):
        return list(map(int, build.split('.')))+[0]*base.count('.') > list(map(int, base.split('.')))+[0]*build.count('.')

    def shortest_gain(deltas, target):
        return min((j-i for i in range(len(deltas)) for j in range(i+1, len(deltas)+1) if sum(deltas[i:j]) >= target), default=0)

    def bonus_share(total, seats, start, seat):
        return total // seats + ((seat-start) % seats < total % seats)

    def rule_allows(rules, key):
        return next((v for k, v in reversed(rules) if k == key or k == '*'), False)

    def can_spell(rack, word):
        return sum(max(0, word.count(c) - rack.count(c)) for c in set(word)) <= rack.count('?')

    def echo_count(times, gap):
        return sum(all(key != other or t-u >= gap for u,other in times[:i]) for i,(t,key) in enumerate(times))

    def marker_value(text):
        return sum({'I':1,'V':5,'X':10}[a] * (-1 if 'IVX'.index(a) < 'IVX'.index(b) else 1) for a,b in zip(text, text[1:]+'I'))

    def tier_cost(units, rates):
        return sum(max(0, min(units, b) - a) * price for (a, price), b in zip(rates, [x for x, _ in rates[1:]]+[units]))

    def unique_span(text):
        return max((j-i for i in range(len(text)) for j in range(i+1, len(text)+1) if len(set(text[i:j].lower())) == j-i), default=0)

    def leap_total(start, end):
        return sum(y % 4 == 0 and (y % 100 != 0 or y % 400 == 0) for y in range(start, end))

    def packet_count(s, limit):
        return sum((next((j for j in range(i+1, len(s)) if s[j] != c), len(s))-i+limit-1)//limit for i,c in enumerate(s) if not i or c != s[i-1])

    def label_column(n):
        return sum((ord(c)-64)*26**i for i, c in enumerate(reversed(n.upper())))

    def best_bundle(prices, credit):
        return max((x+y for i,x in enumerate(prices) for y in prices[i+1:] if x+y <= credit), default=-1)

    def paint_edges(grid):
        return sum(4*row.count('X') for row in grid) - 2*sum(a == b == 'X' for row in grid + list(zip(*grid)) for a,b in zip(row,row[1:]))


class Broken:
    def rain_units(bars):
        return sum(max(bars)-x for x in bars)

    def csv_width(line):
        return 1 + line.count(',')

    def newer(build, base):
        return build > base

    def shortest_gain(deltas, target):
        return next((i for i in range(1, len(deltas)+1) if sum(deltas[:i]) >= target), 0)

    def bonus_share(total, seats, start, seat):
        return total // seats + (seat < total % seats)

    def rule_allows(rules, key):
        return dict(rules).get(key, False)

    def can_spell(rack, word):
        return all(word.count(c) <= rack.count(c) + rack.count('?') for c in word)

    def echo_count(times, gap):
        return sum(i == 0 or t-times[i-1][0] >= gap or key != times[i-1][1] for i,(t,key) in enumerate(times))

    def marker_value(text):
        return text.count('I') + 5*text.count('V') + 10*text.count('X')

    def tier_cost(units, rates):
        return units * next(p for a,p in reversed(rates) if units >= a)

    def unique_span(text):
        return len(set(text.lower()))

    def leap_total(start, end):
        return sum(y % 4 == 0 for y in range(start, end))

    def packet_count(s, limit):
        return sum((s.count(c)+limit-1)//limit for c in set(s))

    def label_column(n):
        return sum((ord(c)-64)*26**i for i, c in enumerate(n.upper()))

    def best_bundle(prices, credit):
        return max((x+y for x in prices for y in prices if x+y <= credit), default=-1)

    def paint_edges(grid):
        return sum(4*row.count('X') - 2*row.count('XX') for row in grid)


class LogicCheckTests(unittest.TestCase):
    def test_logic_check_bank(self):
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
