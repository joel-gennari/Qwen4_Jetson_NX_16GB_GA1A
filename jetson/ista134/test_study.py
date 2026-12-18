import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from jetson.ista133 import report as prior
from jetson.ista134 import bundle
from quality.ista131.report import originals


class Diagnostics(unittest.TestCase):
    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'diagnostics'
            bundle.build(root)
            subprocess.run(['bash','-n',root/'run'],check=True)
            for item in root.glob('*.py'):
                compile(item.read_text(),item.name,'exec')
            for file in root.glob('*.json'):
                for job in json.loads(file.read_text()):
                    self.assertEqual(set(job), {'name','kind','arm','budget','limit','prompt'})
                    self.assertEqual((job['arm'],job['budget'],job['limit']), ('guided512',512,1024))
            self.assertFalse((root/'grade.py').exists())

    def test_diagnostic_set(self):
        solved = set(prior.report()['candidate']['passed'])
        changes = [r['name'] for r,ok in originals() if ok != (r['name'] in solved)]
        self.assertEqual(changes,[j['name'] for j in bundle.traded()])
        self.assertEqual(solved.intersection(changes),{'choose_jobs'})

    def test_fixed_instruction(self):
        for original, altered in zip(bundle.traded(), bundle.derive(bundle.traded()), strict=True):
            self.assertEqual(altered,dict(original,prompt=original['prompt']+'\n\n'+bundle.DERIVE))
            self.assertNotIn(original['name'],bundle.DERIVE)

    def test_reject_unreviewed_subset(self):
        from jetson.ista134.subset import diagnostic
        with self.assertRaises(ValueError):
            diagnostic('need.issubset(done)')

    def test_split_redelivery(self):
        from jetson.ista134 import report
        old,_ = report.reference()
        rows = prior.records(report.ROOT,'split')
        calls = report.validate_load(rows,'split',old)
        self.assertFalse(rows)
        self.assertEqual(len(calls),20)
        self.assertFalse(any(r['cached'] for r in calls))
        rows = prior.records(report.ROOT,'split')
        rows[1]['cached'] = 1
        with self.assertRaisesRegex(ValueError,'cold request'):
            report.validate_load(rows,'split',old)

    def test_bank_partition(self):
        from jetson.ista134.grade import bank_for
        def names(key):
            return {job['name'] for job in bank_for(key)[0]}
        self.assertEqual(names('traded')|names('rest'),names('full'))
        self.assertEqual(len(names('rest')),14)
        self.assertFalse(names('fresh') & names('full'))

    def test_placement_requires_same_delivery(self):
        from jetson.ista134 import report
        old,_ = report.reference()
        rows = prior.records(report.ROOT,'screen')
        rows[1]['generated'] += 1
        with self.assertRaisesRegex(ValueError,'Cannot reuse grade'):
            report.replay(rows,'gpu8',old)

    def test_frozen_prompt_binding(self):
        from jetson.ista134 import report
        rows = prior.records(report.ROOT,'screen')
        rows[1]['prompt_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'Wrong task'):
            report.bind(rows[1:7],bundle.traded(),'gpu8',1.5)

    def test_short_split_anchors(self):
        from jetson.ista134 import router
        snippet = """bool do_checkpoint = params_base.n_ctx_checkpoints > 0;
while (slot.prompt.n_tokens() < slot.task->n_tokens() && batch.size() < n_batch) {
    const int tail = slot.task->n_tokens() > 2048 ? 128 : n_ubatch;
    const int n_last = std::min(n_batch, offset);
}
if (do_checkpoint) {
                        create_checkpoint(slot, n_tokens_cur, pos_min, pos_max);
}"""
        result = router.patch(snippet)
        self.assertIn('ista_short && slot.task->params.sampling.penalty_present == 0.0f', result)
        self.assertIn('std::min(ista_fill, offset)', result)
        self.assertIn('do_checkpoint && !ista_short', result)
        self.assertIn('ista_text ? 252 : 128', result)
        for bad in (result, snippet.replace('offset','shift'),snippet.replace('create_checkpoint','save')):
            with self.assertRaises(ValueError):
                router.patch(bad)

    def test_separate_validation(self):
        from quality.ista134 import tasks
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle.build(root/'normal')
            self.assertFalse((root/'normal/fresh.json').exists())
            bundle.build(root/'qualified',validation=True)
            self.assertEqual(json.loads((root/'qualified/fresh.json').read_text()),tasks())
            self.assertFalse((root/'qualified/repairs.py').exists())

    def test_published_outcomes(self):
        from ga1a_os import ista_session
        from jetson.ista134 import report
        outcome = report.report()
        self.assertEqual(ista_session.REPAIR_SHA,report.TRANSFER)
        self.assertEqual(outcome['split']['solves'],17)
        self.assertEqual(outcome['transfer']['solves'],19)
        self.assertTrue(outcome['transfer']['advance'])
        self.assertEqual(outcome['transfer']['changes']['lost'],[])
        self.assertEqual(outcome['validation']['changes']['gained'],['pass_price'])
        self.assertEqual(outcome['validation']['after']['solves'],6)
        self.assertTrue(outcome['validation']['fresh_ok'] and outcome['validation']['preserved'])
        self.assertEqual(outcome['workstation']['matched'], 'dispatch_wait')
        self.assertEqual(outcome, json.loads((report.ROOT/'summary.json').read_text()))
