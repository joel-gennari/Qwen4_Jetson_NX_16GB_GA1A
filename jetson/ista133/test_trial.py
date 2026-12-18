"""Synthetic validation for the isolated long prompt comparison."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from ga1a_os import ista_session
from jetson.ista133 import bundle, grade, projects, router


class LongContext(unittest.TestCase):
    def test_pinned_anchors(self):
        fixture = """bool do_checkpoint = params_base.n_ctx_checkpoints > 0;
while (slot.prompt.n_tokens() < slot.task->n_tokens() && batch.size() < n_batch) {
const int tail = slot.task->n_tokens() > 2048 ? 128 : n_ubatch;
}"""
        patched = router.patch(fixture)
        self.assertIn('!ista_short &&',patched)
        self.assertIn('128, n_batch',patched)
        self.assertIn('batch.size() < ista_fill',patched)
        self.assertIn('ista_text ? 252 : 128',patched)
        for other in (patched, fixture+fixture, fixture.replace('128','129')):
            with self.assertRaises(ValueError):
                router.patch(other)

    def test_project_pair_changes_only_order(self):
        frames = projects.fixtures()
        self.assertEqual(len(frames),8)
        for i in (0,1):
            for turn in (0,1):
                a, _, target_a = frames[f'{i}A{turn}']
                b, _, target_b = frames[f'{i}B{turn}']
                self.assertEqual(target_a,target_b)
                self.assertCountEqual(a.splitlines(),b.splitlines())
                self.assertNotEqual(a,b)
                self.assertEqual(a.splitlines()[-1], b.splitlines()[-1])

    def test_bundle_and_launch(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)/'run'
            bundle.build(out)
            subprocess.run(['bash','-n',out/'run'],check=True)
            for file in out.glob('*.py'):
                compile(file.read_text(),file.name,'exec')
            compile((out/'desktop.txt').read_text(),'desktop.txt','exec')
            self.assertFalse((out/'projects.py').exists())
            self.assertFalse((out/'grade.py').exists())
            self.assertFalse((out/'review.py').exists())
            self.assertEqual(len(grade.cases()),20)
            for batch in (128,256,512):
                ctx,flags = ista_session.ISTA_PROFILES['ista32']
                cmd, env = ista_session.ista_command(out,ctx,flags,batch=batch)
                for name, value in (('-b',batch),('-ub',batch),('-c',32768),('-np',1)):
                    self.assertEqual(cmd.count(name),1)
                    self.assertEqual(cmd[cmd.index(name)+1],str(value))
                self.assertIn('router/r6',env['LD_LIBRARY_PATH'])

    def test_saved_comparison(self):
        import json
        from jetson.ista133 import report
        evidence = report.report()
        self.assertEqual(evidence, json.loads((report.ROOT/'summary.json').read_text()))
        self.assertEqual(evidence['control']['passed'], evidence['candidate']['passed'])
        self.assertEqual(evidence['identical_repairs'], 20)
        self.assertEqual(evidence['candidate']['solves'], 15)

    def test_reject_early_reuse_and_detached_results(self):
        import json
        from jetson.ista133 import report
        rows = report.records(report.ROOT, 'screen')
        rows[5]['cached'] = 1000
        with self.assertRaisesRegex(ValueError,'changed opening'):
            report.recall(rows[2:6], (*report.KINDS,'replace'))
        rows = report.records(report.ROOT, 'control')
        grades = json.loads((report.ROOT/'grades.json').read_text())['control']
        grades[0]['sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError,'Detached grade'):
            report.repairs(rows[1:21],grades)
