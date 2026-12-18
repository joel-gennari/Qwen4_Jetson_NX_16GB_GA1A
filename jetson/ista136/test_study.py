"""Keep the experiment aligned with actual workstation requests."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os import desktop, ista_harness as ista
from jetson.ista135 import bundle as old
from jetson.ista136 import bundle, report
from quality.ista135 import tasks as prior
from quality.ista136 import fresh, tasks


class Study(unittest.TestCase):
    def test_previous_complete_prompts(self):
        for held in (False,True):
            jobs = prior(held=held)
            controls = [r for r in old.joint_requests(jobs) if r['arm']=='complete']
            for j,r in zip(jobs,controls,strict=True):
                with old.fixture(j) as ws:
                    q = 'Fix first.py and second.py together. Review caller.py.\n'+j['prompt']
                    parts = ista.inputs(ws,ista.requested_pair(q),q)
                    self.assertEqual(ista.pair_prompt(parts,q,[]),r['prompt'])

    def test_terminal_requests(self):
        for job in tasks()+tasks(True)+fresh.tasks():
            link = Mock(live=False,pending=None,prefix=True,paired=True)
            link.request.side_effect = lambda op,data=None: data if op=='model' else 'invalid'
            with bundle.fixture(job) as ws,redirect_stdout(StringIO()):
                session = desktop.Session(ws,link,Mock(),False)
                session.turn('/model ista32')
                parts,row = bundle.render(ws,job,'trace')
                self.assertEqual(len(parts),6)
                explicit = '/pair '+' '.join(job['targets'])+' '+job['prompt']
                for question in (job['prompt'],explicit):
                    link.request.reset_mock()
                    with patch('builtins.input',return_value='y'),self.assertRaises(ValueError):
                        session.turn(question)
                    link.request.assert_called_once_with('pair',[row['prompt'],'short'])
                    self.assertIsNone(ws.undo_preview())

    def test_order_and_bundle(self):
        with tempfile.TemporaryDirectory() as folder:
            for stage,order in [('screen','effeeffe'),('confirm','ff'),('workstation','t'),('trace','tttttt'),('fresh','tt')]:
                path = Path(folder)/stage
                bundle.build(path,stage)
                rows = json.loads((path/'requests.json').read_text())
                self.assertEqual(''.join(r['arm'][0] for r in rows),order)
                for r in rows:
                    self.assertEqual(r['partial'],int(r['arm']=='excerpt'))
                    self.assertNotIn('preview.py"',r['prompt'])
                    self.assertNotIn('result',r)
                self.assertEqual((path/'desktop.txt').exists(),stage=='workstation')

    def test_grade_binding(self):
        grade = json.loads((report.ROOT/'screen-grades.json').read_text())[0]
        rows,_ = report.measured(report.ROOT,'screen')
        totals = report.counts(False)[rows[0]['name']]
        report.validate(rows[0],grade,totals)
        with self.assertRaises(ValueError):
            report.validate(rows[0],dict(grade,sha256='0'*64),totals)

    def test_development_decisions(self):
        summary = report.revision()
        self.assertTrue(summary['screen']['advance'])
        self.assertFalse(summary['initial_qualified'])
        self.assertEqual(summary['revision']['lost'],[])
        self.assertTrue(summary['revision']['advance'])
        self.assertEqual(len(summary['revision']['trace']['solved']),5)

    def test_missing_check_or_false_pass_cannot_score(self):
        row = report.measured(report.ROOT,'screen')[0][0]
        grade = json.loads((report.ROOT/'screen-grades.json').read_text())[0]
        totals = report.counts()[row['name']]
        grade['result']['caller']['passed'] -= 1
        with self.assertRaisesRegex(ValueError,'independent checks'):
            report.validate(row,grade,totals)

    def test_replay_evidence_and_promotion_gate(self):
        result = report.report()
        self.assertEqual(result,json.loads((report.ROOT/'summary.json').read_text()))
        self.assertEqual(result['fresh']['trace']['solved'],['helpdesk'])
        self.assertFalse(result['qualified'])
        self.assertEqual(set(result['workstation']),{'ista','ista32'})
