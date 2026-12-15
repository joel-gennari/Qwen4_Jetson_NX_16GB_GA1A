"""Offline regression checks for the sanitised evaluator records, without model replies."""
from collections import Counter
import json
import unittest

from quality.long65 import analysis, evaluate, evaluator, extended, recheck, screen
from quality.long65.trial import OUT
from quality.review27.client import digest


class EvaluatorResultsTests(unittest.TestCase):
    def test_saved_summary(self):
        saved = json.loads((OUT / 'analysis.json').read_text())
        self.assertEqual(saved, dict(natural=analysis.natural(), controlled=analysis.probes()))
        totals = saved['natural']['all']
        self.assertEqual(totals['n'], 36)
        self.assertEqual(totals['scores'], {
            'direct': {'pass': 33, 'wrong': 3},
            'distilled': {'pass': 32, 'wrong': 3, 'format': 1},
            'checked': {'pass': 32, 'wrong': 2, 'format': 1, 'blocked': 1},
        })
        self.assertEqual(totals['gained_vs_distilled'], ['neighbours'])
        self.assertEqual(totals['lost_vs_distilled'], ['passport'])
        self.assertEqual(totals['gained_vs_direct'], ['rail', 'dial'])
        self.assertEqual(totals['lost_vs_direct'], ['trace', 'launch', 'passport'])

    def test_natural_pairs(self):
        # The first six repeated the cold solver for KEEP. Later runs recorded
        # only the first identical call. Private draft text is unavailable here.
        counts = Counter()
        seen = set()
        for group in ('fresh', *extended.NATURAL):
            pilot = group == 'fresh'
            bank = evaluate.cases(group) if pilot else extended.cases(group)
            jobs = evaluate.jobs(group, OUT) if pilot else extended.jobs(group)
            for case, job, row in zip(bank, jobs, analysis.read(group), strict=True):
                key = case['id']
                with self.subTest(group=group, case=key):
                    self.assertNotIn(key, seen)
                    seen.add(key)
                    self.assertEqual(key, row['id'])
                    if not pilot:
                        self.assertEqual(case['category'], row['category'])
                    calls = row['calls']
                    self.assertFalse(calls['interpret']['blocked'])
                    verdict = calls['evaluate']['decision']
                    self.assertEqual(verdict == 'keep', calls['evaluate']['answer_sha256'] == digest('KEEP'))
                    for stage, call in calls.items():
                        self.assertEqual((call['id'], call['stage'], call['finish']), (key, stage, 'stop'))
                        self.assertEqual(call['cache_n'], 0)
                        self.assertTrue(call['thought'])
                        self.assertEqual(call['budget'], 1536 if stage in evaluate.ARMS else 1024)

                    # Rebuild the publicly reproducible requests. Substitute
                    # distinct placeholders only where private text is required.
                    simulated = {}

                    def send(stage, body):
                        simulated[stage] = screen.fingerprint(body)
                        if stage == 'evaluate':
                            return {'keep': 'KEEP', 'replace': 'REPLACE\nNew', 'ask': 'ASK Which?'}[verdict], 'stop'
                        return 'Draft', 'stop'

                    (evaluator.run if pilot else screen.run)(job, send)
                    self.assertEqual(list(calls), list(simulated))
                    for stage in ('direct', 'interpret'):
                        self.assertEqual(calls[stage]['prompt_sha256'], simulated[stage])

                    if verdict == 'keep' and not pilot:
                        first = 'checked' if job['checked_first'] else 'distilled'
                        self.assertEqual(row['shared'], first)
                        counts['shared'] += 1
                    else:
                        self.assertNotIn('shared', row)
                        if verdict == 'ask':
                            self.assertNotIn('checked', calls)
                            self.assertEqual(extended.effective(row, 'checked'), 'blocked')
                        else:
                            a, b = calls['distilled'], calls['checked']
                            self.assertEqual(a['prompt_sha256'] == b['prompt_sha256'], verdict == 'keep')
                            if verdict == 'keep':
                                self.assertEqual(a['answer_sha256'], b['answer_sha256'])
                                counts['repeated'] += 1
                    # Every exact pass in this run matches even before stripping.
                    # The sole recognised wrapper in this bank was bold text.
                    for arm in evaluate.ARMS:
                        stage = arm if arm == 'direct' else row.get('shared', arm)
                        if stage not in calls:
                            self.assertEqual((arm, verdict), ('checked', 'ask'))
                            continue
                        answer = calls[stage]['answer_sha256']
                        want = case['expected']
                        grade = 'wrong'
                        if answer == digest(want):
                            grade = 'pass'
                        elif answer == digest('**' + want + '**'):
                            grade = 'format'
                        self.assertEqual(extended.effective(row, arm), grade)
        self.assertEqual(len(seen), 36)
        self.assertEqual(counts, {'shared': 26, 'repeated': 5})

    def test_same_draft_recheck(self):
        revised = []
        for group in ('fresh', *extended.NATURAL):
            previous, replay = analysis.read(group), analysis.read('v' + group)
            for case, old, new in zip(recheck.cases(group), previous, replay, strict=True):
                self.assertEqual(old['id'], new['id'])
                source = new['calls']['source']
                self.assertNotEqual(source['prompt_sha256'], old['calls']['evaluate']['prompt_sha256'])
                self.assertEqual(new['unchanged'], source['decision'] == 'keep')
                self.assertEqual(new['score'], extended.effective(old, 'distilled'))
                if new['unchanged']:
                    self.assertEqual(source['answer_sha256'], digest('KEEP'))
                    self.assertNotIn('revised', new['calls'])
                else:
                    self.assertEqual(source['decision'], 'replace')
                    revised.append(case['id'])
                    trial = new['calls']['revised']
                    original = old['calls'][old.get('shared', 'distilled')]
                    self.assertNotEqual(trial['prompt_sha256'], original['prompt_sha256'])
                    self.assertEqual(trial['answer_sha256'], digest(case['expected']))
                    self.assertEqual(trial['grade'], new['score'])
        self.assertEqual(revised, ['window', 'tiebreak'])

    def test_controlled_pairs(self):
        # These are 24 draft variants of 12 sources, not 24 new tasks.
        proposals = {}
        for group in extended.PROBES:
            for case, job, row in zip(extended.cases(group), extended.jobs(group), analysis.read(group), strict=True):
                key = case['id'], case['changed']
                self.assertEqual(key, (row['id'], row['changed']))
                self.assertNotIn(key, proposals)
                calls = row['calls']
                proposals[key] = calls
                hashes = {}
                screen.review(job, lambda name, body: hashes.update({name: screen.fingerprint(body)}))
                self.assertEqual(list(calls), list(hashes))
                for mode, call in calls.items():
                    self.assertEqual(call['prompt_sha256'], hashes[mode])
                    self.assertEqual(call['finish'], 'stop')
                    self.assertIn(call['decision'], ('keep', 'replace'))
                    self.assertEqual(call['decision'] == 'keep', call['answer_sha256'] == digest('KEEP'))
        ids = {key for key, _ in proposals}
        self.assertEqual(len(ids), 12)
        review = json.loads((OUT / 'review.json').read_text())['paired_drafts']
        for mode, false_alarms in [('standard', 5), ('source', 3)]:
            flagged = {k for k in ids if proposals[k, False][mode]['decision'] == 'replace'}
            changed = {k for k in ids if proposals[k, True][mode]['decision'] == 'replace'}
            self.assertEqual(len(flagged), false_alarms)
            self.assertEqual(changed, ids if mode == 'standard' else ids - {'folio'})
            self.assertEqual(set(review[mode]['target_corrected']), ids - {'folio'})
            self.assertTrue(set(review[mode]['correct_draft_lost_order']) <= flagged)
