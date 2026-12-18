"""Check the frozen project comparison on disposable files without a model."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from jetson.ista135 import bundle, report, review
from quality.ista135 import tasks


def patch_text(job, name, replacement='    return []'):
    original = job['files'][name].splitlines()[-1]
    return f'EDIT {name}\n<<<<<<< SEARCH\n{original}\n=======\n{replacement}\n>>>>>>> REPLACE'


class Study(unittest.TestCase):
    def test_matched_inputs(self):
        rows = list(bundle.requests(tasks()))
        self.assertEqual(len(rows),24)
        self.assertEqual([r['arm'] for r in rows[::2]],['current','repair','repair','current']*3)
        for idx,job in enumerate(tasks()):
            start = idx*4
            for a,b in zip(rows[start:start+2], rows[start+2:start+4], strict=True):
                self.assertEqual(a['prompt'],b['prompt'])
                self.assertNotEqual(a['penalty'],b['penalty'])
                self.assertEqual(sha256(a['prompt'].encode()).hexdigest(),a['prompt_sha256'])
                self.assertIn('Fix '+a['target']+' only.',a['prompt'])
                self.assertIn(job['prompt'],a['prompt'])
                for text in job['files'].values():
                    self.assertIn(json.dumps(text),a['prompt'])

    def test_private_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ref in (True,False):
                root = Path(tmp)/str(ref)
                bundle.build(root,iq1=ref)
                self.assertEqual({p.name for p in root.iterdir()},
                                 {'peer.py','trial.py','requests.json','probe.py','run','study.py'})
                jobs = json.loads((root/'requests.json').read_text())
                expected = bundle.reference(tasks()) if ref else list(bundle.requests(tasks()))
                self.assertEqual(jobs,expected)
                self.assertTrue(all(set(j)=={'prompt','prompt_sha256','name','target','arm','penalty'}
                                    for j in jobs))

    def test_delivery_errors(self):
        job = tasks()[0]
        with bundle.fixture(job) as ws:
            def status(text, finish='stop'):
                return review.proposal(ws,job,dict(finish=finish,target='first.py'),text)[0]
            self.assertEqual(status(patch_text(job,'second.py')),'wrong_file')
            self.assertEqual(status(patch_text(job,'first.py'),'length'),'cutoff')
            self.assertEqual(status('try this\n'+patch_text(job,'first.py')),'format')
            self.assertEqual(status(patch_text(job,'first.py')+'\n'+patch_text(job,'second.py')),'format')
            self.assertEqual(ws.read('first.py').text,job['files']['first.py'])

    def test_pair_and_stale_input(self):
        job = tasks()[0]
        with tempfile.TemporaryDirectory() as home, patch.dict('os.environ',HOME=home):
            for stale in (None, 'second.py', 'caller.py'):
                with self.subTest(stale=stale), bundle.fixture(job) as ws:
                    changes = []
                    for target in bundle.TARGETS:
                        status, change = review.proposal(ws,job,dict(finish='stop',target=target),
                                                         patch_text(job,target))
                        self.assertEqual(status,'applicable')
                        changes.append(change)
                    if stale:
                        (ws.root/stale).write_text('changed\n')
                        with self.assertRaises(ValueError):
                            review.apply_pair(ws,job,changes)
                        self.assertEqual(ws.read('first.py').text,job['files']['first.py'])
                    else:
                        result = review.apply_pair(ws,job,changes)
                        self.assertEqual(result['caller.py'],job['files']['caller.py'])
                        self.assertTrue(all(result[k].endswith('    return []\n') for k in bundle.TARGETS))

    def test_no_partial_credit(self):
        calls = [dict(target=t,name='x',arm='current',finish='stop',sha256='a') for t in bundle.TARGETS]
        score = dict(name='x',arm='current',edits=['applicable','format'],answers=['a','a'],
                     result=None,verify_ms=0)
        self.assertFalse(report.validate(calls,score,{}))
        with self.assertRaises(ValueError):
            report.validate(calls,dict(score,result={'solved':True}),{})
        with self.assertRaises(ValueError):
            report.validate(calls,dict(score,answers=['a','b']),{})

    def test_joint_order_and_whole_replies(self):
        job = tasks()[0]
        first, second = [patch_text(job, target) for target in bundle.TARGETS]
        row, = bundle.coordinated([job])
        self.assertEqual(row['arm'],'joint')
        self.assertIn('exactly two edits',row['prompt'])
        self.assertNotIn('exactly one edit',row['prompt'])
        with bundle.fixture(job) as ws:
            def pair_ok(text):
                blocks = review.targets(dict(row,finish='stop'),text)
                return all(review.proposal(ws,job,r,s)[0]=='applicable' for r,s in blocks)
            good = first+'\n'+second
            self.assertTrue(pair_ok(good))
            for bad in (first,second,second+'\n'+first,good+'\nConclusion',good+'\n'+second,
                        'Intro\n'+good,first+'\n'+patch_text(job,'caller.py')):
                self.assertFalse(pair_ok(bad))

    def test_reference_matches_controls(self):
        rows = list(bundle.requests(tasks()))
        expected = [dict(row,arm='iq1') for row in rows if row['arm']=='current']
        self.assertEqual(bundle.reference(tasks()),expected)
        with tempfile.TemporaryDirectory() as tmp:
            for label in ['iq1','joint']:
                root = Path(tmp)/label
                bundle.build(root,**{label:True})
                jobs = json.loads((root/'requests.json').read_text())
                self.assertEqual(len(jobs),12 if label=='iq1' else 18)
                self.assertEqual({j['arm'] for j in jobs},{'iq1'} if label=='iq1' else set(bundle.JOINT))
                self.assertEqual((root/'study.py').read_bytes(),
                                 Path(__file__).with_name('reference.py' if label=='iq1' else 'study.py').read_bytes())

    def test_complete_changes_only_read_instruction(self):
        rows = [r for r in bundle.joint_requests(tasks()) if r['arm'] != 'functions']
        self.assertEqual([r['arm'] for r in rows],['joint','complete','complete','joint']*3)
        for a,b in zip(rows[::2],rows[1::2],strict=True):
            old, new = (a,b) if a['arm']=='joint' else (b,a)
            self.assertIn('READ relative/path',old['prompt'])
            self.assertNotIn('READ relative/path',new['prompt'])
            self.assertIn('included in full',new['prompt'])
            self.assertEqual(old['prompt'].split('Propose exactly')[1],
                             new['prompt'].split('Propose exactly')[1])
            self.assertEqual(old['prompt'].split('If more information')[0],
                             new['prompt'].split('All three files')[0])
            self.assertEqual(old['penalty'],new['penalty'])
        job = tasks()[0]
        with bundle.fixture(job) as ws:
            parts = review.targets(dict(rows[0],finish='stop'),'READ second.py')
            self.assertEqual([review.proposal(ws,job,r,s)[0] for r,s in parts],['redundant_read']*2)

    def test_functions_require_both_original_signatures(self):
        job = tasks()[0]
        first = 'def live_seats(events):\n    return []'
        second = 'def first_block(seats, width):\n    return 1'
        good = first+'\n\n'+second
        for bad in (first,second,second+'\n'+first,good+'\npass',good+'\n'+first,
                    'import os\n'+good,good.replace('width','size'),'@wrap\n'+good,
                    'Answer\n'+good,good.replace('events','events=None')):
            self.assertIsNone(review.replacements(job,bad))
        fence = chr(96)*3
        for text in [good,fence+'python\n'+good+'\n'+fence]:
            with bundle.fixture(job) as ws:
                row = dict(arm='functions',finish='stop')
                for (request,block),expected in zip(review.targets(row,text,job),(first,second),strict=True):
                    status, change = review.proposal(ws,job,request,block)
                    self.assertEqual(status,'applicable')
                    self.assertEqual(change[1],expected+'\n')

    def test_reference_record_binding(self):
        rows, _ = report.measured(report.ROOT,'iq1')
        grades = json.loads((report.ROOT/'iq1-grades.json').read_text())
        grade = grades[0]
        totals = report.counts()[grade['name']]
        self.assertTrue(report.validate(rows[:2],grade,totals))
        tampered = dict(grade,result=dict(grade['result'],solved=False))
        with self.assertRaises(ValueError):
            report.validate(rows[:2],tampered,totals)
        with self.assertRaises(ValueError):
            report.validate(rows[:2],grade,dict(totals,caller=1))
        with tempfile.TemporaryDirectory() as directory:
            rows = (report.ROOT/'iq1.jsonl').read_text().splitlines()
            rows[2] = json.dumps(dict(json.loads(rows[2]),penalty=0.0))
            (Path(directory)/'iq1.jsonl').write_text('\n'.join(rows))
            with self.assertRaises(ValueError):
                report.measured(Path(directory),'iq1')

    def test_confirmation_is_disjoint_and_one_attempt(self):
        original = {j['name'] for j in tasks()}
        with self.assertRaises(ValueError):
            bundle.confirmation(None)
        for arm in bundle.JOINT:
            rows = bundle.confirmation(arm)
            self.assertEqual(len(rows),4)
            self.assertEqual([r['name'] for r in rows],[j['name'] for j in tasks(held=True)])
            self.assertTrue(all(r['name'] not in original and r['arm']==arm
                                and r['penalty']==0.0 and r['target']=='both' for r in rows))

    def test_selected_method_and_identical_inputs(self):
        outcome = report.development()
        self.assertFalse(outcome['advance'])
        self.assertEqual(outcome['selected'],'complete')
        self.assertEqual(outcome['joint_advance'],{'joint':False,'complete':True,'functions':False})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle.build(root/'ista',confirm=True)
            bundle.build(root/'iq1',confirm=True,iq1=True)
            self.assertEqual((root/'ista/requests.json').read_bytes(),(root/'iq1/requests.json').read_bytes())
            self.assertNotEqual((root/'ista/study.py').read_bytes(),(root/'iq1/study.py').read_bytes())

    def test_saved_confirmation(self):
        summary = report.report()
        self.assertEqual(summary,json.loads((report.ROOT/'summary.json').read_text()))
        result = summary['confirmation']
        self.assertTrue(result['confirmed'])
        self.assertEqual(result['ista']['checks_passed'],10846)
        self.assertEqual(result['iq1']['solves'],3)
        self.assertEqual(set(result['ista']['passed'])-set(result['iq1']['passed']),{'relative_route'})
