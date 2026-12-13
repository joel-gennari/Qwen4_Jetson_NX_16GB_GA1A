"""Validate all six banks without using any generated implementation."""
from collections import defaultdict
from fractions import Fraction
from itertools import combinations, permutations, product
import json
import unittest

from quality.adaptive47.challenge import TASKS
from quality.adaptive47.challenge_cases import BANK, PUBLIC, cases, examples


class Challenge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {key: cases(key) + examples(key) for key in BANK}

    def test_inputs(self):
        self.assertEqual(len(TASKS), 6)
        self.assertCountEqual([t['id'] for t in TASKS], BANK)
        self.assertCountEqual(PUBLIC, BANK)
        for task in TASKS:
            key = task['id']
            header = task['prompt'].splitlines()[0]
            self.assertIn('def ' + task['name'] + '(', header)
            hidden, visible = cases(key), examples(key)
            self.assertEqual(len(hidden), 64)
            self.assertEqual(len(visible), 5)
            self.assertEqual(json.loads(json.dumps(self.rows[key])), hidden + visible)
            self.assertEqual(len({json.dumps(args) for args, _ in self.rows[key]}), 69)
            for args, value in self.rows[key]:
                self.assertEqual(len(args), header.count(',') + 1)
                self.assertIs(type(value), int)
            for args, value in BANK[key][1]:
                self.assertEqual(BANK[key][0](*args), value, key)

    def test_examples(self):
        answers = {
            'pressroom': [3, 2, 1, 2, 8],
            'vouchers': [1, 6, 3, 2, 1],
            'enamel': [1, 3, 3, 1, 1],
            'probes': [7, -1, -1, 18, 0],
            'draws': [1000000, 0, 551746, 0, -1],
            'turntable': [0, 16, 0, 4, 0],
        }
        for key, values in answers.items():
            self.assertEqual([v for _, v in examples(key)], values)

    def test_latest_start_schedules(self):
        for (jobs, wash, rest), result in self.rows['pressroom']:
            # Work backward from deadlines. Position zero means no waiver.
            def feasible(order, skip):
                starts = []
                for i in reversed(range(len(order))):
                    release, deadline, duration, ink, _ = jobs[order[i]]
                    limit = deadline
                    for j, start in enumerate(reversed(starts), i+1):
                        other = jobs[order[j]][3]
                        gap = rest if ink == other else wash if j == i+1 and j != skip else 0
                        limit = min(limit, start - gap)
                    if limit - duration < release:
                        return False
                    starts.append(limit - duration)
                return True

            values = [0]
            for size in range(1, len(jobs)+1):
                for group in combinations(range(len(jobs)), size):
                    if any(feasible(order, skip)
                           for order in permutations(group) for skip in range(size)):
                        values.append(sum(jobs[i][4] for i in group))
            self.assertEqual(result, values.count(max(values)), jobs)

    def test_wallet_as_event_history(self):
        # Snapshots contain the active grant and purchase history. Recompute
        # its effect at each purchase and count only that purchase's deficit.
        for (events,), expected in self.rows['vouchers']:
            log, saves, deficit = [], [], 0
            for t, op, x, y in events:
                if op <= 2:
                    log.append((t, op, x, y))
                if op == 2:
                    lots = []
                    for minute, action, amount, life in log:
                        if action == 1:
                            lots.append([minute+life, amount])
                        else:
                            lots.sort(key=lambda lot: lot[0])
                            for lot in lots:
                                if lot[0] > minute:
                                    used = min(lot[1], amount)
                                    lot[1] -= used
                                    amount -= used
                    deficit += amount
                elif op == 3:
                    saves = [(k, snapshot) for k, snapshot in saves if k != x]
                    saves.append((x, tuple(log)))
                elif op == 4:
                    for i, (name, snapshot) in enumerate(saves):
                        if name == x:
                            log = list(snapshot)
                            saves = saves[:i+1]
                            break
            self.assertEqual(deficit, expected, events)

    def test_all_fusion_histories(self):
        for (ring, steps), expected in self.rows['enamel']:
            # Preserve every history, including rotations, until the last step.
            histories = [(0, ring)]
            for _ in range(steps):
                following = []
                for score, colors in histories:
                    for i, b in enumerate(colors):
                        a = colors[i-1]
                        new = colors[:]
                        new[i-1] = (2*a+b) % 5
                        new.pop(i)
                        following.append((score+a-b, new))
                histories = following
            best = max(score for score, _ in histories)
            seen, count = set(), 0
            for score, design in histories:
                if score == best and tuple(design) not in seen:
                    count += 1
                    for j in range(len(design)):
                        seen.add(tuple(design[-j:] + design[:-j]))
            self.assertEqual(count, expected, ring)

    def test_probe_report_table(self):
        # Enumerate all partial observations. A possible prefix with two
        # compatible rows and no unused tests is intrinsically ambiguous.
        adaptive_gain = False
        for (patterns, costs), expected in self.rows['probes']:
            remaining = {}
            n = len(costs)
            for obs in product((0, 1, -1), repeat=n):
                possible = sum(sum(x != -1 and x != y for x, y in zip(obs, row)) <= 1
                               for row in patterns)
                options = []
                if possible > 1:
                    for j, x in enumerate(obs):
                        if x == -1:
                            worst = max(remaining[obs[:j] + (b,) + obs[j+1:]] for b in (0, 1))
                            options.append(costs[j] + worst)
                remaining[obs] = 0 if possible <= 1 else min(options, default=float('inf'))
            value = remaining[(-1,) * n]
            self.assertEqual(expected, -1 if value == float('inf') else value)
            if expected > 0:
                fixed = min(sum(costs[j] for j in subset)
                            for size in range(1, n+1) for subset in combinations(range(n), size)
                            if all(sum(a[j] != b[j] for j in subset) >= 3
                                   for a, b in combinations(patterns, 2)))
                adaptive_gain |= expected < fixed
        self.assertTrue(adaptive_gain)

    def test_forward_mass(self):
        for (red, blue, reports), expected in self.rows['draws']:
            # Current bag counts suffice, since both totals are conserved.
            states = {(i, red[i], blue[i]): Fraction(1, 2) for i in (0, 1)}
            for report in reports:
                after = defaultdict(Fraction)
                for (start, r, b), mass in states.items():
                    if r and report != 0:
                        after[start, sum(red)-r+1, sum(blue)-b] += mass * r / (r+b)
                    if b and report != 1:
                        after[start, r, b-1] += mass * b / (r+b)
                states = after
            p = sum(v for (i, _, _), v in states.items() if i == 0)
            total = sum(states.values())
            self.assertEqual(expected, p * 1000000 // total if total else -1)

    def test_simultaneous_moves_by_subset(self):
        for (arrows, ticks), expected in self.rows['turntable']:
            count = 0
            cells = arrows[:]
            for _ in range(ticks):
                positions = [i for i, x in enumerate(cells) if x]
                goals = [(i+cells[i]) % len(cells) for i in positions]
                allowed = [i for i, goal in zip(positions, goals) if goals.count(goal) == 1]
                # The largest collision-free move set includes every cycle.
                chosen = next(subset for size in reversed(range(len(allowed)+1))
                              for subset in combinations(allowed, size)
                              if len({d if i in subset else i for i, d in zip(positions, goals)})
                              == len(positions))
                count += len(chosen)
                after = [0] * len(cells)
                for i, d in zip(positions, goals):
                    if i in chosen:
                        after[d] = cells[i]
                    else:
                        after[i] = -cells[i]
                cells = after
            self.assertEqual(count, expected, arrows)
