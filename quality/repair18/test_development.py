"""Check the bank against handwritten implementations without running task text."""
import ast
import inspect
import json
import textwrap
import unittest

from quality.repair18.development import TASKS


class Fixed:
    def parking_fee(minutes, free, rate):
        return max(0, (minutes - free + 14) // 15) * rate

    def shared_days(a, b, c, d):
        return max(0, min(b, d) - max(a, c) + 1)

    def trip_duration(start, finish):
        return (finish - start) % 1440

    def mask_account(code, keep):
        return '*' * (len(code) - keep) + code[max(0, len(code) - keep):]

    def tag_total(tags):
        return len({tag.strip().lower() for tag in tags if tag.strip()})

    def valid_sequence(ids):
        return bool(ids) and all(a < b for a, b in zip(ids, ids[1:]))

    def config_value(line):
        return line.split('#', 1)[0].strip()

    def reopened_count(closed, reopened):
        return len(set(closed) & set(reopened))

    def in_domain(host, domain):
        return host.lower() == domain.lower() or host.lower().endswith('.' + domain.lower())

    def single_permission(flags, mask):
        return (flags & mask) != 0 and (flags & mask) & ((flags & mask) - 1) == 0

    def route_label(parts):
        return '/'.join(part.strip() for part in parts if part.strip())

    def refund_total(amounts, limit):
        return sum(min(limit, -x) for x in amounts if x < 0)


class Broken:
    def parking_fee(minutes, free, rate):
        return max(0, (minutes - free) // 15) * rate

    def shared_days(a, b, c, d):
        return max(0, min(b, d) - max(a, c))

    def trip_duration(start, finish):
        return abs(finish - start)

    def mask_account(code, keep):
        return '*' * (len(code) - keep) + code[-keep:]

    def tag_total(tags):
        return len({tag.lower() for tag in tags if tag})

    def valid_sequence(ids):
        return all(a <= b for a, b in zip(ids, ids[1:]))

    def config_value(line):
        return line.strip().split('#')[0]

    def reopened_count(closed, reopened):
        return sum(ticket in closed for ticket in reopened)

    def in_domain(host, domain):
        return host.lower().endswith(domain.lower())

    def single_permission(flags, mask):
        return (flags & mask) == 1

    def route_label(parts):
        return '/'.join(part.strip() for part in parts if part)

    def refund_total(amounts, limit):
        return min(limit, sum(-x for x in amounts if x < 0))


class Repair18DevelopmentBankTests(unittest.TestCase):
    def test_repair18_development_bank(self):
        self.assertEqual(len(TASKS), 12)
        self.assertEqual(len({task[0] for task in TASKS}), 12)
        for name, params, spec, broken, examples, hidden in TASKS:
            with self.subTest(task=name):
                self.assertTrue(spec.strip())
                self.assertEqual(len(examples), 2)
                self.assertGreaterEqual(len(hidden), 5)
                good = getattr(Fixed, name)
                bad = getattr(Broken, name)
                for fn in (good, bad):
                    self.assertEqual(str(inspect.signature(fn)), f"({params})")
                    tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
                    statement, = tree.body[0].body
                    self.assertIsInstance(statement, ast.Return)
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
                        self.assertEqual(got, expected)
                        wrong = bad(*args)
                        failures += type(wrong) is not type(expected) or wrong != expected
                        self.assertEqual(json.dumps(args), key)
                    self.assertGreater(failures, 0)


if __name__ == "__main__":
    unittest.main()
