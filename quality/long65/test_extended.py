from itertools import permutations
import unittest

from quality.long65 import challenges, evaluator, extended, screen


class ExtendedTests(unittest.TestCase):
    def test_balance(self):
        ids = set()
        for group in extended.NATURAL:
            batch = list(extended.jobs(group))
            self.assertEqual(len(batch), 6)
            for job in batch:
                self.assertEqual(set(job), {'id', 'turns', 'fixed', 'reminder', 'direct_first', 'checked_first'})
                ids.add(job['id'])
        self.assertEqual(len(ids), 30)
        arms = {}
        for group in extended.PROBES:
            for c, job in zip(extended.cases(group), extended.jobs(group), strict=True):
                self.assertEqual(set(job), {'id', 'turns', 'fixed', 'draft', 'reverse'})
                arms.setdefault(job['id'], {})[c['changed']] = job['draft']
        self.assertEqual(len(arms), 12)
        for clean_and_changed in arms.values():
            self.assertNotEqual(clean_and_changed[True], clean_and_changed[False])

    def test_isolation(self):
        for group in extended.NATURAL:
            for job in extended.jobs(group):
                for answer in ('KEEP', 'REPLACE\nCorrect the task', 'ASK What is missing?'):
                    sent = {}

                    def send(stage, body):
                        sent[stage] = body
                        return (answer if stage == 'evaluate' else 'Draft'), 'stop'

                    screen.run(job, send)
                    self.assertEqual(len(sent), 5 if answer.startswith('REPLACE') else 4)
                    if answer == 'KEEP':
                        original = dict(sent)
                        evaluator.run(job, send)
                        self.assertEqual(sent['checked'], sent['distilled'])
                        self.assertTrue(all(sent[k] == v for k, v in original.items()))
                    if answer.startswith('ASK'):
                        self.assertNotIn('checked', sent)
        for job in extended.jobs('pairs1'):
            seen = {}
            screen.run(job, lambda stage, body: seen.update({stage: body}))
            standard = seen['standard']
            self.assertEqual(standard['messages'][0]['content'], evaluator.EVALUATOR)
            standard['messages'][0]['content'] = screen.SOURCE_FIRST
            self.assertEqual(standard, seen['source'])

    def test_reference(self):
        bank = {c['id']: c for c in challenges.CASES}
        # Independently compute answers from the synthetic records without executing model outputs.
        def check(key, value):
            self.assertEqual(bank[key]['expected'], str(value), key)

        def rows(key):
            return [r.split() for r in bank[key]['fixed'].splitlines()]

        check('cache', 'B')  # A accepts expiry, C loses zero, D mutates.
        check('refund', 'total IS NOT NULL')
        check('window', 'now - 300 < stamp <= now')
        pairs = [('p', 'A'), ('q', 'B'), ('p', 'C'), ('t', 'D'), ('q', 'E')]
        check('trace', ''.join(dict(pairs).values()))
        graph = {r[0][:-1]: r[1:] for r in rows('depth')[1:]}

        def walk(node, depth):
            yield node
            if depth < 2:
                for child in graph.get(node, []):
                    yield from walk(child, depth + 1)

        check('depth', ','.join(walk('r', 0)))
        check('sku', 'B')  # A keeps outer whitespace, C drops zeros, D drops internal spaces.
        check('launch', 49 - (27 - 1))
        latest = {name: tag for name, status, tag in rows('folio') if status == 'approved'}
        check('folio', latest['Tess']+';'+latest['Uma'])
        valid, = [p for p in permutations(('Ari', 'Jo', 'Kay', 'Eli'))
                  if p.index('Ari') < p.index('Jo') < p.index('Kay') == p.index('Eli') - 1]
        check('seats', valid[1])
        check('register', len({(day, who) for day, who in rows('register') if day != 'Sat'}))
        check('lineup', bank['lineup']['fixed'].replace(', Gold ', ', Silver '))
        check('walk', min((int(time), -int(km), name) for name, km, m, time in rows('walk')[1:]
                          if int(km) >= 8 and int(m) <= 120)[2])
        check('split', bank['split']['fixed'].replace('?', '1'))
        events = rows('cancel')[1:]
        last = {n: i for i, (n, _) in enumerate(events)}
        alive = [n for i, (n, event) in enumerate(events) if last[n] == i and event == 'confirm']
        check('cancel', '['+','.join(alive)+']')
        check('merge', 'R3')  # R1 reverses precedence, R2 mutates, R4 chooses one mapping.
        check('clamp', bank['clamp']['fixed'].replace('X', 'max(0, start)'))
        check('beads', min(142//12, (69-4-3)//6))
        ready = [k for colour, k in rows('keys') if colour == 'green']
        check('keys', ' '.join(k for k in ready if int(k) == min(map(int, ready))))
