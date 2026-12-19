import json
import unittest

from quality.ista142.loop import RULES, bank, experiment, grade, improves, score


class TestLoop(unittest.TestCase):
    def test_challenge_oracle(self):
        # Recompute each prefix independently via its base-three expansion.
        def final(deltas):
            for length in range(1, len(deltas)+1):
                value = sum(d*3**i for i, d in enumerate(reversed(deltas[:length]))) % 47
                if value >= 40:
                    break
            return value

        seen = set()
        for split in range(3):
            rows, answers = bank(4, split, True)
            self.assertEqual((len(rows), len(answers)), (8, 8))
            for row, expected in zip(rows, answers):
                self.assertNotIn(tuple(row), seen)
                seen.add(tuple(row))
                self.assertEqual(final([max(n-2, 0) for n in row])
                                 - final([n % 6 for n in row]), expected)

    def test_patch_challenge(self):
        seen = set()
        for split in range(3):
            rows, answers = bank(5, split, True)
            self.assertEqual((len(rows), len(answers)), (8, 8))
            for row, answer in zip(rows, answers):
                self.assertNotIn(str(row), seen)
                seen.add(str(row))
                for index, (x, y) in enumerate(row['pairs']):
                    matches = [i for i, (a, b, c) in enumerate(row['options'], 1)
                               if divmod(a*x+b, 11)[1]+c == y]
                    self.assertEqual(matches, [answer] if index else [1, 2, 3, 4, 5])
        prompts = []
        def ask(prompt):
            prompts.append(prompt)
            return json.dumps(bank(5, 0, len(prompts) == 2)[1]), 'stop'
        experiment(5, ask, lambda **kw: None, lambda: 3600)
        self.assertEqual(len(prompts), 2)
        self.assertIn(json.dumps(bank(5, 0, True)[0]), prompts[1])

    def test_challenge_eligibility(self):
        for goal, seconds in [(3, 3600), (4, 1799), (5, 1799)]:
            prompts = []
            def ask(prompt):
                prompts.append(prompt)
                return json.dumps(bank(goal, 0)[1]), 'stop'
            experiment(goal, ask, lambda **kw: None, lambda: seconds)
            self.assertEqual(len(prompts), 1)

        def answer(split, miss=0):
            values = bank(4, split, True)[1]
            values[0] += miss
            return json.dumps(values)
        replies = iter([json.dumps(bank(4, 0)[1]), answer(0, 1), 'Track both runs.',
                        answer(0), answer(1, 1), answer(1), answer(2), answer(2, 1)])
        prompts, events = [], []
        def ask(prompt):
            prompts.append(prompt)
            return next(replies), 'stop'
        experiment(4, ask, lambda **kw: events.append(kw), lambda: 3600)
        self.assertNotIn('%47', prompts[0])
        self.assertTrue(all('%47' in p for p in prompts[1:]))
        self.assertEqual(events[-1]['result'], 'review required')

    def test_banks(self):
        for goal in RULES:
            seen = set()
            for split in range(3):
                rows, answers = bank(goal, split)
                self.assertEqual(len(rows), 8)
                self.assertEqual(score(json.dumps(answers), answers), list(range(1, 9)))
                for row, answer in zip(rows, answers):
                    self.assertNotIn(str(row), seen)
                    seen.add(str(row))
                    if goal == 5:
                        self.assertEqual([answer], [
                            i for i, (a, b, c) in enumerate(row['options'], 1)
                            if all((a*x+b) % 11+c == y for x, y in row['pairs'])])

    def test_grading(self):
        self.assertEqual(grade('```json\n[1]\n```', [1]), (None, 'fenced'))
        self.assertEqual(grade('', [1]), (None, 'empty'))
        self.assertEqual(grade('[1]', [1, 2]), (None, 'wrong length'))
        for reply in ('[true]', '[1.0]', '1', '[]', 'text'):
            self.assertIsNone(score(reply, [1]))
        self.assertFalse(improves([1], [2, 3]))
        self.assertFalse(improves(None, [1]))
        self.assertFalse(improves([1], [1]))

    def test_rejections_change_feedback(self):
        prompts, events = [], []
        def ask(prompt):
            prompts.append(prompt)
            return ('[]' if len(prompts) == 1 else 'Use 7 steps.'), 'stop'
        experiment(2, ask, lambda **kw: events.append(kw), lambda: 3600)
        self.assertEqual(len(set(prompts)), 21)
        self.assertIn(events[2]['reason'], prompts[2])
        self.assertEqual(events[0]['delivery'], 'wrong length')
        self.assertEqual(events[-1]['result'], 'invalid control, diagnostic only')

    def test_confirmation(self):
        def answer(split, miss):
            values = bank(1, split)[1]
            values[0] += miss
            return json.dumps(values)
        for loss in (0, 1):
            replies = iter([answer(0, 1), 'Check the boundary.', answer(0, 0),
                            answer(1, 1), answer(1, 0), answer(2, loss), answer(2, 1)])
            events = []
            experiment(1, lambda _: (next(replies), 'stop'), lambda **kw: events.append(kw), lambda: 3600)
            self.assertEqual(events[-1]['result'], 'confirmation failed' if loss else 'review required')
