"""Handwritten references, seeded defects and integration paths for the harder bank."""
import ast
import inspect
import json
import textwrap
import unittest


class Fixed:
    def busiest_hour(visits):
        return max((sum(lo <= h < hi for lo, hi in visits) for h in range(24)), default=0)

    def extra_staff(peak, ratio, booked):
        return max(0, max(2, (peak + ratio - 1) // ratio) - booked) if peak else 0

    def latest_release(tags):
        return '.'.join(map(str, max((tuple(map(int, tag.split('.'))) for tag in tags), default=(0, 0, 0))))

    def next_build(version, radix):
        return '.'.join(str((sum(int(v)*radix**(2-i) for i, v in enumerate(version.split('.'))) + 1) // radix**p % radix) for p in (2, 1, 0))

    def redeemable(coins, owed):
        return max((sum(coins[i] for i in range(len(coins)) if mask & (1 << i)) for mask in range(1 << len(coins)) if sum(coins[i] for i in range(len(coins)) if mask & (1 << i)) <= owed), default=0)

    def voucher_due(paid, owed, step):
        return (max(0, owed-paid)+step-1)//step*step

    def subject_base(subject):
        return next((' '.join(subject[i:].lower().split()) for i in range(len(subject)+1) if not subject[i:].lower().startswith(('re:', 'fw:')) and (i == 0 or all(subject[j:j+3].lower() in ('re:', 'fw:') for j in range(0, i, 3)) and i % 3 == 0)), '')

    def thread_id(key, history):
        return next((n for k, n in reversed(history) if key and k == key and n > 0), 0)

    def sheet_count(pages, last):
        return (len({p for p in pages if 1 <= p <= last})+1)//2

    def bind_sets(sheets, copies, capacity):
        return (copies//(capacity//sheets) + bool(copies%(capacity//sheets))) if 0 < sheets <= capacity else -1 if sheets and copies else 0

    def ticks(readings, modulus):
        return sum((b-a)%modulus for a,b in zip(readings,readings[1:]))

    def meter_cost(units, allowance, price):
        return (max(0, units-allowance)*price+50)//100

    def paid_sundays(days, start):
        return sum(max(0, n-30) for i,n in enumerate(days) if (i+start)%7 == 6)

    def overtime_pay(minutes, rate):
        return ((minutes+14)//15*rate*3+7)//8

    def song_length(tracks, seconds):
        return sum(seconds[k] for i,k in enumerate(tracks) if 0 <= k < len(seconds) and (not i or tracks[i-1] != k))

    def repeat_until(length, budget, pause):
        return (budget + pause)//(length + pause) if length else 0

    def blank_rows(board):
        return sum(all(c == '.' for c in row) for row in board if row)

    def clear_bonus(count, combo):
        return 100*sum((combo+i+1)*min(i+1, 3) for i in range(count))

    def seat_hold(requests, now):
        return sum(expiry > now for expiry in dict(requests).values())

    def contiguous_free(held, seats, group):
        return max(0, seats-held)//group*group

    def ballot_winner(votes):
        return min(((-votes.count(n), n) for n in votes if n > 0), default=(0, 0))[1]

    def candidate_label(winner, people):
        return next((' '.join(name.split()) for n,name in people if n == winner and n > 0 and name.strip()), '?')

    def intact_crates(loads, cap):
        return sum(n//cap for n in loads if n > 0)

    def pallet_space(crates, stack, margin):
        return sum(stack+margin for _ in range(crates//stack)) + (crates%stack + margin if crates%stack else 0)


class Broken:
    def busiest_hour(visits):
        return len(visits)

    def extra_staff(peak, ratio, booked):
        return max(0, peak//ratio-booked)

    def latest_release(tags):
        return max(tags,default='0.0.0')

    def next_build(version, radix):
        return '.'.join(version.split('.')[:2]+[str(int(version.split('.')[2])+1)])

    def redeemable(coins, owed):
        return min(sum(coins), owed)

    def voucher_due(paid, owed, step):
        return max(0,owed-paid)

    def subject_base(subject):
        return subject.lower().strip()

    def thread_id(key, history):
        return next((n for k,n in history if k == key), 0)

    def sheet_count(pages, last):
        return (len(pages)+1)//2

    def bind_sets(sheets, copies, capacity):
        return (sheets*copies+capacity-1)//capacity

    def ticks(readings, modulus):
        return max(0, readings[-1]-readings[0]) if readings else 0

    def meter_cost(units, allowance, price):
        return max(0,units-allowance)*price//100

    def paid_sundays(days, start):
        return sum(days[6::7])

    def overtime_pay(minutes, rate):
        return (minutes*rate*3+119)//120

    def song_length(tracks, seconds):
        return sum(seconds[k] for k in tracks if 0 <= k < len(seconds))

    def repeat_until(length, budget, pause):
        return budget//length if length else 0

    def blank_rows(board):
        return sum('.' in row for row in board)

    def clear_bonus(count, combo):
        return 100*count*(combo+1)

    def seat_hold(requests, now):
        return sum(expiry >= now for seat, expiry in requests)

    def contiguous_free(held, seats, group):
        return max(0,seats-held)

    def ballot_winner(votes):
        return max(votes, key=votes.count, default=0)

    def candidate_label(winner, people):
        return dict(people).get(winner, '?')

    def intact_crates(loads, cap):
        return max(0, sum(loads)//cap)

    def pallet_space(crates, stack, margin):
        return crates+margin if crates else 0


class Caller:
    def nursery_cover(busiest_hour, extra_staff, visits, ratio, booked):
        return extra_staff(busiest_hour(visits), ratio, booked)

    def release_rollover(latest_release, next_build, tags, radix):
        return next_build(latest_release(tags), radix)

    def vending_credit(redeemable, voucher_due, coins, owed, step):
        return voucher_due(redeemable(coins, owed), owed, step)

    def mail_thread(subject_base, thread_id, subject, history):
        return thread_id(subject_base(subject), history)

    def print_binding(sheet_count, bind_sets, pages, last, copies, capacity):
        return bind_sets(sheet_count(pages,last), copies, capacity)

    def pulse_meter(ticks, meter_cost, readings, modulus, allowance, price):
        return meter_cost(ticks(readings, modulus), allowance, price)

    def sunday_pay(paid_sundays, overtime_pay, days, start, rate):
        return overtime_pay(paid_sundays(days,start), rate)

    def playlist_runs(song_length, repeat_until, tracks, seconds, budget, pause):
        return repeat_until(song_length(tracks,seconds), budget, pause)

    def tile_clear(blank_rows, clear_bonus, board, combo):
        return clear_bonus(blank_rows(board), combo)

    def ticket_hold(seat_hold, contiguous_free, requests, now, seats, group):
        return contiguous_free(seat_hold(requests,now), seats, group)

    def council_vote(ballot_winner, candidate_label, votes, people):
        return candidate_label(ballot_winner(votes), people)

    def glass_freight(intact_crates, pallet_space, loads, cap, stack, margin):
        return pallet_space(intact_crates(loads,cap), stack, margin)


class HardFixtures(unittest.TestCase):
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
                self.assertTrue(all(f < len(cases) for f in failed), 'Need a regression check')

    def test_two_module_issues(self):
        from quality.round19.hard import TASKS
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
