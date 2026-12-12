"""Exercise only handwritten functions, never task text or model replies."""
import ast
import inspect
import json
import textwrap
import unittest

from quality.repair18.confirmation import TASKS
from quality.repair18.development import TASKS as DEVELOPMENT


class Fixed:
    def unbrand(label, prefix):
        return label[len(prefix):] if label.startswith(prefix) else label

    def meeting_delay(day, target):
        return (target - day) % 7 or 7

    def spare_gloves(colors):
        return sum(colors.count(c) % 2 for c in set(colors))

    def last_setting(rows, key):
        return dict(rows).get(key, 'unset')

    def whole_dollars(cents):
        return (cents + 50 - (cents < 0)) // 100

    def issue_code(code):
        return code.startswith('BUG-') and len(code) == 8 and all(c in '0123456789' for c in code[4:])

    def lost_samples(seq):
        return sum(b - a - 1 for a, b in zip(seq, seq[1:]))

    def free_block(seats):
        return max(map(len, seats.split('1')))

    def weighted_score(scores, weights):
        return sum(s * w for s, w in zip(scores, weights)) // max(1, sum(weights))

    def first_repeat(ids):
        return next((x for i, x in enumerate(ids) if x in ids[:i]), -1)

    def one_typo(left, right):
        return len(left) == len(right) and sum(a != b for a, b in zip(left, right)) == 1

    def quoted_field(value):
        return '"' + '""'.join(value.split('"')) + '"'

    def minimum_topup(changes):
        return -min(sum(changes[:i]) for i in range(len(changes) + 1))

    def sample_median(xs):
        return sorted(xs)[(len(xs) - 1) // 2]

    def adjacent_slots(busy, size):
        return next((i for i in range(size - 1) if i not in busy and i + 1 not in busy), -1)

    def parallel_jobs(jobs, workers):
        return max(sum(jobs[i::workers]) for i in range(workers))


class Broken:
    def unbrand(label, prefix):
        return label.strip(prefix)

    def meeting_delay(day, target):
        return (target - day) % 7

    def spare_gloves(colors):
        return len(colors) - 2 * len(set(colors))

    def last_setting(rows, key):
        return next((v for k, v in rows if k == key), 'unset')

    def whole_dollars(cents):
        return (cents + 50) // 100

    def issue_code(code):
        return code.startswith('BUG-') and code[4:].isdigit()

    def lost_samples(seq):
        return sum(b - a > 1 for a, b in zip(seq, seq[1:]))

    def free_block(seats):
        return seats.count('0')

    def weighted_score(scores, weights):
        return sum(s * w for s, w in zip(scores, weights)) // max(1, len(scores))

    def first_repeat(ids):
        return next((x for x in ids if ids.count(x) > 1), -1)

    def one_typo(left, right):
        return sum(a != b for a, b in zip(left, right)) <= 1

    def quoted_field(value):
        return '"' + value + '"'

    def minimum_topup(changes):
        return max(0, -sum(changes))

    def sample_median(xs):
        return sorted(xs)[len(xs) // 2]

    def adjacent_slots(busy, size):
        return min(set(range(size)) - set(busy), default=-1)

    def parallel_jobs(jobs, workers):
        return max(jobs, default=0)


class Repair18ConfirmationTests(unittest.TestCase):
    def test_confirmation_bank(self):
        self.assertEqual(len(TASKS), 16)
        names = {task[0] for task in DEVELOPMENT}
        for name, params, spec, expression, examples, hidden in TASKS:
            with self.subTest(name=name):
                self.assertTrue(name.isidentifier())
                self.assertNotIn(name, names)
                names.add(name)
                self.assertTrue(spec.strip())
                self.assertEqual(len(examples), 2)
                self.assertGreaterEqual(len(hidden), 5)
                fixed, broken = getattr(Fixed, name), getattr(Broken, name)
                for fn in (fixed, broken):
                    self.assertEqual(str(inspect.signature(fn)), f"({params})")
                    tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
                    statement, = tree.body[0].body
                    self.assertIsInstance(statement, ast.Return)
                self.assertEqual(ast.dump(statement.value), ast.dump(ast.parse(expression, mode='eval').body))
                seen = set()
                for cases in (examples, hidden):
                    failures = 0
                    for args, expected in cases:
                        self.assertIsInstance(args, list)
                        self.assertIn(type(expected), (bool, int, str))
                        key = json.dumps(args, allow_nan=False)
                        self.assertEqual(json.loads(key), args)
                        self.assertNotIn(key, seen)
                        seen.add(key)
                        answer = fixed(*args)
                        self.assertIs(type(answer), type(expected))
                        self.assertEqual(answer, expected, args)
                        wrong = broken(*args)
                        failures += type(wrong) is not type(expected) or wrong != expected
                        self.assertEqual(json.dumps(args), key)
                    self.assertGreater(failures, 0)


if __name__ == "__main__":
    unittest.main()
