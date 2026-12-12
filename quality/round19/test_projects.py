"""Handwritten executable specifications for the paired synthetic module repairs."""
import ast
import inspect
import json
import textwrap
import unittest

from quality.round19.projects import TASKS


class Fixed:
    def blocks_left(count, acks):
        return count - len({x for x in acks if 0 <= x < count})

    def request_count(pending, capacity):
        return (pending + capacity - 1) // capacity

    def failure_streak(history):
        return len(history.split('S')[-1])

    def pause_seconds(failures, ceiling):
        return min(ceiling, 3 * 2 ** (failures - 1)) if failures else 0

    def sku_key(raw):
        return ''.join(raw.split()).upper()

    def on_hand(sku, lines):
        return max(0, sum(delta for key, delta in lines if key == sku))

    def chapter_number(starts, position):
        return sum(x <= position for x in starts) - 1

    def chapter_title(number, titles):
        return (titles[number].strip() if 0 <= number < len(titles) else '') or 'Intro'

    def pass_rate(marks):
        return 100 * marks.count('P') // (len(marks) - marks.count('S')) if len(marks) > marks.count('S') else -1

    def grade_badge(rate):
        return 'none' if rate == -1 else 'green' if rate >= 90 else 'amber' if rate >= 70 else 'red'

    def discount_cents(amount, percent):
        return (amount * percent + 50) // 100

    def apply_credit(discount, amount, minimum):
        return min(amount, max(minimum, amount - discount))

    def file_kind(name):
        return name.split('.')[-1].lower() if '.' in name[1:] else ''

    def codec(kind, compress):
        return ('table' if kind in ('csv', 'tsv') else 'raw') + ('+gz' if compress and kind != 'gz' else '')

    def active_jobs(events):
        return list(dict(events).values()).count('run')

    def admit(busy, limit, wanted):
        return min(wanted, max(0, limit - busy))

    def travel_minutes(legs, rest):
        return sum(legs) + max(0, sum(map(bool, legs)) - 1) * rest

    def arrival_clock(elapsed, start):
        return f'{(start + elapsed) // 60 % 24:02}:{(start + elapsed) % 60:02}'

    def flatten(parts):
        return ' '.join(' '.join(parts).split())

    def teaser(text, limit):
        return text if len(text) <= limit else text[:max(0, limit - 3)] + '...'[:limit]

    def median_sample(values, low, high):
        return next((xs[len(xs) // 2] for xs in [sorted(x for x in values if low <= x <= high)] if xs), 0)

    def nearest_step(value, step):
        return ((value + (step - 1) // 2) // step) * step

    def row_number(seat, width):
        return (seat - 1) // width + 1

    def seat_label(row, seat, width):
        return chr(64 + row) + str((seat - 1) % width + 1 if row % 2 else width - (seat - 1) % width)


class Broken:
    def blocks_left(count, acks):
        return max(0, count - len(acks))

    def request_count(pending, capacity):
        return pending // capacity

    def failure_streak(history):
        return history.count('F')

    def pause_seconds(failures, ceiling):
        return min(ceiling, 3 * failures)

    def sku_key(raw):
        return raw.strip().upper()

    def on_hand(sku, lines):
        return sum(max(0, delta) for key, delta in lines if key == sku)

    def chapter_number(starts, position):
        return sum(x < position for x in starts) - 1

    def chapter_title(number, titles):
        return titles[number] if titles and number < len(titles) else 'Intro'

    def pass_rate(marks):
        return 100 * marks.count('P') // max(1, len(marks))

    def grade_badge(rate):
        return 'green' if rate > 90 else 'amber' if rate > 70 else 'red'

    def discount_cents(amount, percent):
        return amount * percent // 100

    def apply_credit(discount, amount, minimum):
        return max(minimum, amount - discount)

    def file_kind(name):
        return name.split('.')[-1].lower()

    def codec(kind, compress):
        return ('table' if kind == 'csv' else 'raw') + ('+gz' if compress else '')

    def active_jobs(events):
        return len({job for job, state in events if state == 'run'})

    def admit(busy, limit, wanted):
        return wanted if busy + wanted <= limit else 0

    def travel_minutes(legs, rest):
        return sum(legs) + max(0, len(legs) - 1) * rest

    def arrival_clock(elapsed, start):
        return f'{(start + elapsed) // 60:02}:{(start + elapsed) % 60:02}'

    def flatten(parts):
        return ' '.join(part.strip() for part in parts)

    def teaser(text, limit):
        return text if len(text) <= limit else text[:limit] + '...'

    def median_sample(values, low, high):
        return sorted(values)[len(values) // 2] if values else 0

    def nearest_step(value, step):
        return ((value + step // 2) // step) * step

    def row_number(seat, width):
        return seat // width + 1

    def seat_label(row, seat, width):
        return chr(64 + row) + str((seat - 1) % width + 1)


class Caller:
    def upload_resume(blocks_left, request_count, count, acks, capacity):
        return request_count(blocks_left(count, acks), capacity)

    def retry_timer(failure_streak, pause_seconds, history, ceiling):
        return pause_seconds(failure_streak(history), ceiling)

    def sku_import(sku_key, on_hand, raw, lines):
        return on_hand(sku_key(raw), lines)

    def chapter_index(chapter_number, chapter_title, starts, position, titles):
        return chapter_title(chapter_number(starts, position), titles)

    def quality_badge(pass_rate, grade_badge, marks):
        return grade_badge(pass_rate(marks))

    def promo_credit(discount_cents, apply_credit, amount, percent, minimum):
        return apply_credit(discount_cents(amount, percent), amount, minimum)

    def log_export(file_kind, codec, name, compress):
        return codec(file_kind(name), compress)

    def queue_admission(active_jobs, admit, events, limit, wanted):
        return admit(active_jobs(events), limit, wanted)

    def route_window(travel_minutes, arrival_clock, legs, rest, start):
        return arrival_clock(travel_minutes(legs, rest), start)

    def feed_preview(flatten, teaser, parts, limit):
        return teaser(flatten(parts), limit)

    def sample_filter(median_sample, nearest_step, values, low, high, step):
        return nearest_step(median_sample(values, low, high), step)

    def seat_chart(row_number, seat_label, seat, width):
        return seat_label(row_number(seat, width), seat, width)


class ProjectFixtures(unittest.TestCase):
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
