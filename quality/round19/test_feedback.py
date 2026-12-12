"""Handwritten contract examples, independent module defects and integration checks."""
import ast
import inspect
import json
import textwrap
import unittest
from functools import partial


class Fixed:
    def locker_count(events):
        active = set()
        for event in events:
            if event == '!':
                active.clear()
            elif event[0] == '+':
                active.add(event[1:])
            else:
                active.discard(event[1:])
        return len(active)

    def first_room(demand, rooms):
        used = 0
        for i, cap in enumerate(rooms):
            if cap < 0:
                continue
            used += cap
            if demand and used >= demand:
                return i
        return -1

    def sale_total(prices, codes):
        used = set()
        total = 0
        for i in codes:
            if 0 <= i < len(prices) and i not in used:
                total += prices[i]
                used.add(i)
        return total

    def change_left(due, paid, coins):
        if paid < due:
            return -1
        left = paid - due
        for coin in sorted(coins, reverse=True):
            if coin <= left:
                left -= coin
        return left

    def peak_faults(log):
        current = peak = 0
        for c in log:
            if c == 'R':
                current = peak = 0
            elif c == 'G':
                current = 0
            elif c == 'F':
                current += 1
                peak = max(peak, current)
        return peak

    def assigned_team(faults, teams):
        valid = [(capacity, i) for i, (capacity, online) in enumerate(teams)
                 if online and capacity >= faults]
        return min(valid)[1] if valid and faults else -1

    def line_count(words, width):
        rows = used = 0
        for word in words:
            if not word:
                continue
            if used and used + 1 + len(word) <= width:
                used += 1 + len(word)
            else:
                rows += 1
                used = len(word)
        return rows

    def page_count(lines, heights):
        pages = 0
        for height in heights:
            if lines <= 0:
                break
            if height > 1:
                lines -= height - 1
                pages += 1
        return pages if lines <= 0 else -1

    def dirty_since(edits):
        start = -1
        for t, action in edits:
            if action == 'save':
                start = -1
            elif action == 'edit' and start < 0:
                start = t
        return start

    def flush_time(start, period, blocked):
        if start < 0:
            return -1
        t = (start // period + 1) * period
        while t in blocked:
            t += period
        return t

    def open_cost(entries):
        total = 0
        for delta in entries:
            total = 0 if delta is None else max(0, total + delta)
        return total

    def claim_value(value, rules):
        total = 0
        for width, percent in rules:
            part = min(width, value)
            total += (part * percent + 50) // 100
            value -= part
        return total

    def platform(steps, end):
        phase = sum(steps) % (end * 2)
        return min(phase, end * 2 - phase)

    def nearest_lift(position, lifts):
        valid = [(abs(p - position), -p) for p, working in lifts if working]
        return -min(valid)[1] if valid else -1

    def survey_total(rows):
        seen = set()
        total = 0
        for name, score in rows:
            if name not in seen and 0 <= score <= 5:
                seen.add(name)
                total += score
        return total

    def required_items(target, values):
        if target <= 0:
            return 0
        count = 0
        for value in sorted(values, reverse=True):
            if value > 0:
                count += 1
                target -= value
                if target <= 0:
                    return count
        return -1

    def segment_count(path):
        depth = 0
        for part in path.split('/'):
            if part == '..':
                depth = max(0, depth - 1)
            elif part and part != '.':
                depth += 1
        return depth

    def path_label(depth, labels):
        names = [s.strip() for s in labels if s.strip()]
        return names[depth - 1] if 0 < depth <= len(names) else 'root'

    def stable_span(readings, tolerance):
        best = 0
        for i in range(len(readings)):
            for j in range(i + 1, len(readings) + 1):
                if max(readings[i:j]) - min(readings[i:j]) <= tolerance:
                    best = max(best, j-i)
        return best

    def valid_windows(span, width, stride):
        return 1 + (span - width) // stride if span >= width else 0

    def rally_score(rounds):
        combo = total = 0
        for x in rounds:
            if x < 0:
                combo = 0
            elif x > 0:
                combo = min(3, combo + 1)
                total += combo * x
        return total

    def award_code(score, awards):
        best = -1
        code = ''
        for threshold, name in awards:
            if best <= threshold <= score and name:
                best, code = threshold, name
        return code

    def trip_minutes(legs):
        total = 0
        for duration, departure in legs:
            total = max(total, departure) + duration
        return total

    def entry_fee(minute, bands):
        t = minute % 1440
        return sum(fee for a, b, fee in bands if a <= t < b or
                   (a > b and (t >= a or t < b)))

    def final_text(keys):
        value = ''
        for ch in keys:
            if ch == '!':
                value = ''
            elif ch == '<':
                value = value[:-1]
            else:
                value += ch
        return value

    def print_cells(text, width):
        used = 0
        for ch in text:
            used += width - used % width if ch == '_' else 1
        return used

    def build_id(names, prefix):
        ids = [int(n[len(prefix):]) for n in names if n.startswith(prefix)
               and n[len(prefix):].isdigit()]
        return max(ids, default=-1)

    def next_id(current, reserved):
        candidate = current + 1
        while candidate in reserved or candidate % 10 == 0:
            candidate += 1
        return candidate

    def batch_units(rows, day):
        counts = {}
        for batch, expiry, qty in rows:
            counts[batch] = qty if expiry >= day and qty > 0 else 0
        return sum(counts.values())

    def sample_packs(units, sizes):
        count = 0
        for size in sorted(sizes):
            if size > 0 and size <= units:
                count += 1
                units -= size
        return count

    def denied_rides(events, limit):
        riders = denied = 0
        for n in events:
            if n > 0 and riders + n > limit:
                denied += n
            else:
                riders = max(0, riders+n)
        return denied

    def recovery_trip(waiting, seats):
        if waiting <= 0:
            return -1
        for i, capacity in enumerate(seats):
            if capacity > 0:
                waiting -= max(0, capacity - 1)
                if waiting <= 0:
                    return i
        return -1


class Broken:
    def locker_count(events):
        return sum(event.startswith('+') for event in events)

    def first_room(demand, rooms):
        return next((i for i, cap in enumerate(rooms) if cap >= demand), -1)

    def sale_total(prices, codes):
        return sum(prices[i] for i in codes if 0 <= i < len(prices))

    def change_left(due, paid, coins):
        return max(0, paid - due)

    def peak_faults(log):
        return log.count('F')

    def assigned_team(faults, teams):
        return next((i for i, (cap, online) in enumerate(teams) if cap >= faults), -1)

    def line_count(words, width):
        return sum(len(w) for w in words) // width

    def page_count(lines, heights):
        return sum(heights) if lines else 0

    def dirty_since(edits):
        return next((t for t, action in edits if action == 'edit'), -1)

    def flush_time(start, period, blocked):
        return ((start + period - 1) // period) * period if start >= 0 else -1

    def open_cost(entries):
        return max(0, sum(x for x in entries if x is not None))

    def claim_value(value, rules):
        return sum(value * rate // 100 for width, rate in rules)

    def platform(steps, end):
        return sum(steps) % (end + 1)

    def nearest_lift(position, lifts):
        return min((x for x, active in lifts), default=-1)

    def survey_total(rows):
        return sum(v for k, v in rows if 0 <= v <= 5)

    def required_items(target, values):
        return len(values) if sum(values) >= target else -1

    def segment_count(path):
        return len([x for x in path.split('/') if x])

    def path_label(depth, labels):
        return labels[depth - 1] if 1 <= depth <= len(labels) else 'root'

    def stable_span(readings, tolerance):
        return sum(abs(x-readings[0]) <= tolerance for x in readings)

    def valid_windows(span, width, stride):
        return max(0, (span - width) // stride)

    def rally_score(rounds):
        return sum(x for x in rounds if x > 0)

    def award_code(score, awards):
        return next((n for t, n in awards if t <= score), '')

    def trip_minutes(legs):
        return sum(d for d, t in legs)

    def entry_fee(minute, bands):
        return sum(f for a, b, f in bands if a <= minute < b)

    def final_text(keys):
        return ''.join(c for c in keys if c not in '!<')

    def print_cells(text, width):
        return len(text) + text.count("_") * (width - 1)

    def build_id(names, prefix):
        return max((int(n[-1]) for n in names if n and n[-1].isdigit()), default=-1)

    def next_id(current, reserved):
        return current + 1

    def batch_units(rows, day):
        return sum(q for b, e, q in rows if e >= day and q > 0)

    def sample_packs(units, sizes):
        return sum(0 < size <= units for size in sizes)

    def denied_rides(events, limit):
        return max(0, sum(events) - limit)

    def recovery_trip(waiting, seats):
        return next((i for i, n in enumerate(seats) if n >= waiting), -1)



class Caller:
    def locker_allocation(locker_count, first_room, events, rooms):
        return first_room(locker_count(events), rooms)

    def kiosk_refund(sale_total, change_left, prices, codes, paid, coins):
        return change_left(sale_total(prices, codes), paid, coins)

    def fault_dispatch(peak_faults, assigned_team, log, teams):
        return assigned_team(peak_faults(log), teams)

    def poster_layout(line_count, page_count, words, width, heights):
        return page_count(line_count(words, width), heights)

    def save_queue(dirty_since, flush_time, edits, period, blocked):
        return flush_time(dirty_since(edits), period, blocked)

    def expense_policy(open_cost, claim_value, entries, rules):
        return claim_value(open_cost(entries), rules)

    def shuttle_stop(platform, nearest_lift, steps, end, lifts):
        return nearest_lift(platform(steps, end), lifts)

    def survey_supply(survey_total, required_items, rows, values):
        return required_items(survey_total(rows), values)

    def folder_caption(segment_count, path_label, path, labels):
        return path_label(segment_count(path), labels)

    def sensor_capture(stable_span, valid_windows, readings, tolerance, width, stride):
        return valid_windows(stable_span(readings, tolerance), width, stride)

    def rally_prize(rally_score, award_code, rounds, awards):
        return award_code(rally_score(rounds), awards)

    def late_arrival(trip_minutes, entry_fee, legs, bands):
        return entry_fee(trip_minutes(legs), bands)

    def draft_width(final_text, print_cells, keys, width):
        return print_cells(final_text(keys), width)

    def build_sequence(build_id, next_id, names, prefix, reserved):
        return next_id(build_id(names, prefix), reserved)

    def shelf_audit(batch_units, sample_packs, rows, day, sizes):
        return sample_packs(batch_units(rows, day), sizes)

    def ride_overflow(denied_rides, recovery_trip, events, limit, seats):
        return recovery_trip(denied_rides(events, limit), seats)


class FeedbackTests(unittest.TestCase):
    def signature(self, fn, params, expression):
        self.assertEqual(str(inspect.signature(fn)), f'({params})')
        node = ast.parse(textwrap.dedent(inspect.getsource(fn))).body[0]
        self.assertEqual(len(node.body), 1)
        self.assertEqual(ast.dump(node.body[0].value), ast.dump(ast.parse(expression, mode='eval').body))

    def cases(self, examples, hidden, good, broken):
        self.assertEqual(len(examples), 2)
        self.assertGreaterEqual(len(hidden), 4)
        distinct = set()
        for cases in [examples, hidden]:
            counts = [0]*len(broken)
            for args, expected in cases:
                before = json.dumps(args, allow_nan=False)
                self.assertEqual(json.loads(before), args)
                self.assertNotIn(before, distinct)
                distinct.add(before)
                self.assertIn(type(expected), (str, int, bool))
                result = good(*args)
                self.assertIs(type(result), type(expected))
                self.assertEqual(result, expected)
                for i, bad in enumerate(broken):
                    actual = bad(*args)
                    self.assertIs(type(actual), type(expected))
                    counts[i] += actual != expected
                self.assertEqual(before, json.dumps(args))
            self.assertTrue(all(counts), counts)
            if cases is hidden:
                self.assertTrue(all(n < len(cases) for n in counts), counts)

    def test_feedback(self):
        from quality.round19.feedback import TASKS
        self.assertEqual(len(TASKS), 16)
        self.assertEqual(len({task[0] for task in TASKS}), 16)
        self.assertEqual(len({f[0] for task in TASKS for f in task[2:4]}), 32)
        for project, issue, a, b, caller in TASKS:
            for name, params, spec, defect, examples, hidden in [a, b]:
                with self.subTest(project=project, name=name):
                    self.assertTrue(issue and spec)
                    good, bad = getattr(Fixed,name), getattr(Broken,name)
                    self.assertEqual(str(inspect.signature(good)), f'({params})')
                    self.signature(bad,params,defect)
                    self.cases(examples, hidden, good, [bad])
            with self.subTest(project=project):
                run = getattr(Caller,project)
                self.signature(run, f'{a[0]}, {b[0]}, {caller[0]}', caller[1])
                fa, fb = getattr(Fixed,a[0]), getattr(Fixed,b[0])
                da, db = getattr(Broken,a[0]), getattr(Broken,b[0])
                self.cases(*caller[-2:],partial(run,fa,fb),
                           [partial(run,da,fb),partial(run,fa,db),partial(run,da,db)])
