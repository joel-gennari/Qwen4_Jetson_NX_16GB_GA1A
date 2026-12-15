"""Check the frozen synthetic references locally, without calling a model."""
import itertools
import json
import math
import statistics
import unittest
from collections import Counter

from quality.distill64.bank import CASES


class ConversationBankTests(unittest.TestCase):
    def test_bank(self):
        self.assertEqual(Counter(c['split'] for c in CASES), {'dev': 10, 'confirm': 10})
        for key in ('id', 'turns', 'ideal'):
            self.assertEqual(len(set(c[key] for c in CASES)), len(CASES))
        for split in ('dev', 'confirm'):
            selected = [c for c in CASES if c['split'] == split]
            self.assertEqual(Counter(c['category'] for c in selected), {
                'code': 2, 'extraction': 2, 'decision': 2,
                'math': 2, 'writing': 1, 'reasoning': 1,
            })
            self.assertEqual({len(c['turns']) for c in selected}, {2, 3})
            self.assertEqual({bool(c['fixed']) for c in selected}, {False, True})

    def test_conversations(self):
        for c in CASES:
            with self.subTest(case=c['id']):
                self.assertRegex(c['id'], '^[a-z]+$')
                self.assertIsInstance(c['fixed'], str)
                self.assertIsInstance(c['expected'], str)
                self.assertTrue(c['expected'])
                self.assertEqual(c['expected'], c['expected'].strip())
                turn_text = ' '.join(c['turns'])
                self.assertTrue(80 <= len(turn_text.split()) <= 170)
                self.assertTrue(0 < len(c['ideal'].split()) < len(turn_text.split()))
                self.assertTrue(c['anchors'])
                for probe in c['anchors']:
                    self.assertIn(probe, turn_text)
                    self.assertIn(probe, c['ideal'])

    def test_references(self):
        fixed = {c['id']: c['fixed'] for c in CASES}

        def rows(name, header=True):
            lines = fixed[name].splitlines()
            return [line.split() for line in (lines[1:] if header else lines)]

        # Derive answers from the supplied data using the corrected user requirements.
        answers = {}
        ledger = rows('kiln')
        after_break = ledger[ledger.index(['BREAK'])+1:]
        answers['kiln'] = next(n for n, club, status in after_break if (club, status) == ('Elm', 'paid'))
        answers['ferry'] = min(
            (arrival, int(fare), boat) for boat, arrival, seats, fare in rows('ferry')
            if int(seats) >= 7 and arrival <= '10:15'
        )[2]
        answers['loom'] = str(14 * 26 + 18 - 85)
        answers['caption'] = ' '.join(w for w in fixed['caption'].split() if w != 'old').capitalize()
        lineups = [p for p in itertools.permutations(['Mina', 'Jo', 'Tia', 'Ravi'])
                   if p[0] == 'Jo' and p.index('Mina') + 1 == p.index('Ravi') < p.index('Tia')]
        self.assertEqual(len(lineups), 1)
        answers['recital'] = lineups[0][2]
        answers['soil'] = str(len({label for shed, state, label, _ in rows('soil')
                                   if shed == 'West' and state == 'dry'}))
        answers['posters'] = str(math.ceil((92 + 2 - 9) / 12))
        answers['tents'] = max(
            (int(area), model) for model, walls, area, price, delivery in rows('tents')
            if walls == 'yes' and int(price) + int(delivery) <= 240
        )[1]
        answers['slug'] = '-'.join(fixed['slug'].lower().split())
        answers['fallback'] = str(next(layer['delay'] for layer in reversed(json.loads(fixed['fallback']))
                                       if layer.get('delay') is not None))
        answers['museum'] = max(
            (int(year), city) for year, title, material, direction, city in rows('museum')
            if (title, material, direction) == ('Reed', 'bronze', 'out')
        )[1]
        answers['choir'] = next(day for day, piano, conductor, count in rows('choir')
                                if piano == conductor == 'yes' and int(count) >= 18)
        answers['mural'] = str(11 * 8 - 9 * 6)
        credits = reversed(rows('byline', header=False))
        answers['byline'] = ' + '.join(last for _, last, role in credits if role == 'host')
        options = [lou for kai, bea, lou in itertools.permutations(range(1, 4))
                   if lou < bea and abs(kai - bea) > 1]
        self.assertEqual(len(options), 1)
        answers['lockers'] = str(options[0])
        answers['seabirds'] = ','.join(dict.fromkeys(observer for observer, bird, count in rows('seabirds')
                                                     if bird == 'tern' and int(count) > 6))
        answers['supper'] = str((36 + 78 + 18) // 6 - 18)
        eligible = {key: list(map(int, scores)) for key, status, *scores in rows('bakeoff') if status != 'late'}
        answers['bakeoff'] = max(eligible, key=lambda k: (statistics.median(eligible[k]), min(eligible[k])))
        versions = [v for v in fixed['build'].splitlines() if v.startswith('2.') and not v.endswith('-rc')]
        answers['build'] = max(versions, key=lambda v: tuple(map(int, v.split('.'))))
        answers['slice'] = json.dumps(json.loads(fixed['slice'])[2:9:3], separators=(',', ':'))
        self.assertEqual(answers, {c['id']: c['expected'] for c in CASES})


if __name__ == '__main__':
    unittest.main()
