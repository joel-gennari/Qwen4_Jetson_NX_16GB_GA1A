"""Handwritten references for the frozen 12-ticket repair bank."""
import inspect
import json
import sys
import textwrap
import unittest

from quality.budget21.cases import TASKS
from quality.round19 import evaluate


class Fixed:
    def line_extent(text, tab):
        best = col = 0
        for c in text:
            if c == '\n':
                col = 0
            elif c == '\t':
                col += tab - col % tab
            else:
                col += 1
            best = max(best, col)
        return best

    def view_count(extent, width, overlap):
        if not extent:
            return 0
        remaining = max(0, extent - width)
        step = width - overlap
        return 1 + (remaining + step - 1) // step

    def elapsed_ticks(samples, modulus):
        return sum((b - a) % modulus for a, b in zip(samples, samples[1:]))

    def round_even(ticks, unit):
        q, r = divmod(ticks, unit)
        return q + int(2*r > unit or (2*r == unit and q % 2 == 1))

    def island_size(links):
        group = {0}
        for i in range(len(links)):
            for a, b in links:
                if a in group or b in group:
                    group = group.union([a, b])
        return len(group)

    def relay_count(size, fan):
        total = 0
        while size > 1:
            size = (size + fan - 1) // fan
            total += size
        return total

    def lamp_state(size, spans):
        return ''.join(str(sum(a <= i <= b for a, b in spans) % 2) for i in range(size))

    def ring_groups(bits):
        if '0' not in bits:
            return 1
        return sum(bits[i] == '1' and bits[i-1] == '0' for i in range(len(bits)))

    def stamp_hits(text, stamp):
        i = hits = 0
        while i + len(stamp) <= len(text):
            if all(c == '?' or c == text[i+j] for j, c in enumerate(stamp)):
                hits += 1
                i += len(stamp)
            else:
                i += 1
        return hits

    def free_stamps(hits, cost):
        gifts = 0
        while hits >= cost:
            gifts += 1
            hits -= cost - 1
        return gifts

    def wrap_depth(boxes):
        peak = level = 0
        for ch in boxes:
            level += 1 if ch == '(' else -1
            if level < 0:
                return -1
            peak = max(peak, level)
        return -1 if level else peak

    def foam_volume(depth, side):
        return -1 if depth < 0 else (side + 2 * depth) ** 3 - side ** 3

    def digit_sum(code):
        total = 0
        for i, c in enumerate(reversed(code)):
            value = int(c) * (1 if i % 2 == 0 else 2)
            total += value // 10 + value % 10
        return total

    def check_gap(total, base):
        return (-total) % base

    def free_rows(board):
        blocked = set()
        for i, row in enumerate(board):
            if '#' in row:
                blocked = blocked.union([i-1, i, i+1])
        return sum(i not in blocked for i in range(len(board)))

    def usable_desks(rows, seats):
        return sum(seats - (i % 3) for i in range(rows))

    def safe_minutes(readings, threshold):
        total = 0
        for i in range(1, len(readings)):
            start, value = readings[i-1]
            if value <= threshold:
                total += readings[i][0] - start
        return total

    def inspections(minutes, period, skip):
        due = minutes // period
        return due - due // skip

    def stripe_width(heights):
        best = 0
        for start in range(len(heights)):
            for end in range(start+1, len(heights)+1):
                if min(heights[start:end]) >= end - start:
                    best = max(best, end - start)
        return best

    def frame_tiles(side, border):
        return side ** 2 - max(0, side - 2 * border) ** 2

    def path_depth(path):
        depth = 0
        for part in path.split('/'):
            if part == '..':
                depth = max(0, depth - 1)
            elif part not in ('', '.'):
                depth += 1
        return depth

    def list_entries(depth, fan):
        return sum(fan ** n for n in range(depth + 1))

    def fade_level(commands):
        level = 0
        for cmd in commands:
            if cmd == 'r':
                level = 0
            elif cmd == '+':
                level = min(9, level + 2)
            else:
                level //= 2
        return level

    def blend_value(level, base, target):
        return ((9 - level) * base + level * target) // 9


class FixtureTests(unittest.TestCase):
    def test_reference(self):
        self.assertEqual(len(TASKS), 12)
        self.assertEqual(len({t[0] for t in TASKS}), 12)
        self.assertEqual(len({fn[0] for t in TASKS for fn in t[2:4]}), 24)
        for ticket, issue, a, b, caller in TASKS:
            with self.subTest(ticket=ticket):
                self.assertTrue(issue)
                first, second = getattr(Fixed, a[0]), getattr(Fixed, b[0])
                n = len(inspect.signature(first).parameters)
                for fn, body in [(first, a), (second, b)]:
                    self.assertEqual(str(inspect.signature(fn)), f'({body[1]})')
                    self.assertTrue(body[2] and body[3])
                extra = b[1].partition(', ')[2]
                suffix = ', ' + extra if extra else ''
                self.assertEqual(caller[0], a[1] + suffix)
                self.assertEqual(caller[1], f'{b[0]}({a[0]}({a[1]}){suffix})')

                def integrated(*args):
                    return second(first(*args[:n]), *args[n:])

                for fn, part in [(first, a), (second, b), (integrated, caller)]:
                    visible, hidden = part[-2:]
                    self.assertEqual((len(visible), len(hidden)), (2, 8))
                    seen = set()
                    for args, expected in visible + hidden:
                        before = json.dumps(args, allow_nan=False)
                        self.assertEqual(json.loads(before), args)
                        self.assertNotIn(before, seen)
                        seen.add(before)
                        actual = fn(*args)
                        self.assertIs(type(actual), type(expected))
                        self.assertEqual(actual, expected)
                        self.assertEqual(before, json.dumps(args))

    def check_defect(self, result):
        checks = result['checks']
        self.assertEqual(checks[:2], ['wrong', 'wrong'])
        self.assertEqual(set(checks[2:]), {'pass', 'wrong'})

    @unittest.skipUnless(sys.platform == 'darwin', 'Requires restricted macOS worker')
    def test_restricted_worker(self):
        for task in TASKS:
            with self.subTest(ticket=task[0]):
                good, bad = [], []
                for name, params, _, defect, visible, hidden in task[2:4]:
                    good.append(textwrap.dedent(inspect.getsource(getattr(Fixed, name))))
                    bad.append(f'def {name}({params}):\n    return {defect}')
                    self.assertEqual(evaluate.test(name, good[-1], visible + hidden)['status'], 'pass')
                    self.check_defect(evaluate.test(name, bad[-1], visible + hidden))
                self.assertEqual(evaluate.pipeline(task, good)['status'], 'pass')
                for sources in (bad, [good[0], bad[1]], [bad[0], good[1]]):
                    self.check_defect(evaluate.pipeline(task, sources))


if __name__ == '__main__':
    unittest.main()
