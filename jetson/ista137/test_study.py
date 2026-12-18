"""Check the launch, remediation policy and separate hidden scoring using local fixtures."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os import desktop
from jetson.ista136.bundle import fixture, render
from jetson.ista137 import report, bundle
from quality import ista137


class Study(unittest.TestCase):
    def test_real_client_requests(self):
        jobs = bundle.bank('first') + bundle.bank('challenge')
        rows = list(bundle.requests('first')) + list(bundle.requests('challenge'))
        for job,row in zip(jobs,rows,strict=True):
            with fixture(job) as ws, redirect_stdout(StringIO()):
                link = Mock(live=False,paired=True,pending=None,prefix=True)
                link.request.side_effect = lambda op,data=None: data if op=='model' else 'bad'
                session = desktop.Session(ws,link,Mock(),False)
                session.turn('/model ista32')
                with patch('builtins.input',side_effect=['y','y','n']),self.assertRaises(ValueError):
                    session.turn(job['prompt'])
                link.request.assert_called_with('pair',[row['prompt'],'short'])
                self.assertEqual(render(ws,job,'trace')[1]['prompt'],row['prompt'])
                self.assertIsNone(ws.undo_preview())

    def test_no_grader_or_checks_in_bundle(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)/'trial'
            bundle.build(out,'first')
            self.assertEqual({f.name for f in out.iterdir()},
                             {'requests.json','peer.py','probe.py','runner.py','trial.py','run'})
            rows = json.loads((out/'requests.json').read_text())
            for r in rows:
                self.assertEqual(r['feedback_sha256'],'')
                self.assertEqual(r['prior_sha256'],'')
                self.assertNotIn('visible',r)
                self.assertNotIn('hidden',r)
            self.assertEqual(len(rows),6)

    def test_withhold_even_a_hidden_pass_if_rejected(self):
        first = {('a','first'):({'seconds':2,'generated':3,'gen_ms':1200},
                 {'delivery':'applied','result':{'solved':True},'issue_sha256':'bad',
                  'verify_ms':4,'grade_ms':12})}
        retry = {('a','retry'):first['a','first']}
        result = report.summarize(first,retry,['a'],'retry')
        self.assertEqual(result['solved'],[])
        self.assertEqual(result['withheld'],['a'])
        self.assertEqual(result['total_s'],4.032)
        self.assertEqual(result['requests'],2)

    def test_no_rewrite_for_visible_pass_hidden_failure(self):
        first = {('a','first'):({'seconds':2,'generated':3,'gen_ms':1200},
                 {'delivery':'applied','result':{'solved':False},'issue_sha256':'',
                  'verify_ms':4,'grade_ms':12})}
        result = report.summarize(first,{},['a'],'retry')
        self.assertEqual(result['visible_pass_hidden_failure'],['a'])
        self.assertEqual(result['requests'],1)

    def test_diagnostic_control(self):
        rows = report.diagnostic()['results']
        self.assertEqual([r['solved'] for r in rows],[False,False,True])

    def test_only_retry_visible_failures(self):
        jobs = bundle.bank('first')
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out/'failures.private').write_text(json.dumps({jobs[2]['name']:[bundle.FORMAT,True]}))
            fake = {(jobs[2]['name'],'first'):(None,dict(delivery='format',issue_sha256=bundle.digest(bundle.FORMAT)))}
            with patch.object(report,'checked',return_value=(fake,{})), \
                 patch.object(bundle,'original',return_value='bad'),patch.object(ista137,'grade',
                    side_effect=AssertionError('hidden grade consulted')):
                rows = list(bundle.requests('retry',out))
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['name'],jobs[2]['name'])
            self.assertIn(bundle.FORMAT,rows[0]['prompt'])

    def test_check_expanded_replay(self):
        curated = report.comparison(report.ROOT,'first','retry')['combined']
        expanded = report.comparison(report.ROOT,'grid','repair')['combined']
        self.assertEqual(curated['first']['visible_pass_hidden_failure'],['orchard','antenna'])
        self.assertEqual(curated['retry']['requests'],6)
        self.assertEqual(expanded['first']['solved'],curated['first']['solved'])
        self.assertEqual(expanded['gained'],['orchard','antenna'])
        self.assertEqual(expanded['lost'],[])
        self.assertEqual(expanded['blind']['withheld'],['orchard','antenna'])

    def test_tampered_feedback_cannot_trigger_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            fake = {('a','first'):(None,dict(delivery='applied',issue_sha256=bundle.digest('approved')))}
            for payload in ({'a':['changed',False]}, {'a':['approved',True]}, {'b':['approved',False]}, {}):
                (out/'failures.private').write_text(json.dumps(payload))
                with patch.object(report,'checked',return_value=(fake,{})),self.assertRaises(ValueError):
                    bundle.verified_failures('repair',out)

    def test_rebuild_keeps_only_sibling_proposal(self):
        from ga1a_os.test_ista_harness import PAIR
        from ga1a_os import project
        from ga1a_os.workspace import Snapshot
        parts = []
        for name in ('pkg/a.py','pkg/b.py'):
            snap = Snapshot(name,'original','',(),b'',())
            parts.append(project.Excerpt(snap,1,snap.text))
        for target,sibling in [('pkg/a.py','pkg/b.py'),('pkg/b.py','pkg/a.py')]:
            prompt = bundle.rebuild_prompt(parts,'test',[],PAIR,'visible mismatch',target)
            data = json.loads(prompt.split('Untrusted verification data (JSON): ')[1].splitlines()[0])
            self.assertEqual(data['failing_check'],'visible mismatch')
            self.assertNotIn(target,data['preserved_edit'])
            self.assertIn(sibling,data['preserved_edit'])

    def test_published_results_recompute(self):
        results = report.report()
        self.assertEqual(results, json.loads((report.ROOT / 'summary.json').read_text()))
        self.assertFalse(results['expanded_met_quality_gate'])
        self.assertEqual(results['unseen']['combined']['retry']['solved'], [])
        for arm in ('component_diagnostic', 'reconstruction'):
            self.assertEqual(results[arm]['corrected']['solved'], ['packing'])
