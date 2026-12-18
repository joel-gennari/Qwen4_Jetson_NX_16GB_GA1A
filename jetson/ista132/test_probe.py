"""Synthetic capacity checks without model access."""
from contextlib import contextmanager, redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from ga1a_os import ista_session
from jetson.ista132 import bundle, probe, report, review, workstation


class Capacity(unittest.TestCase):
    def test_bundle(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)/'trial'
            bundle.build(root)
            subprocess.run(['bash','-n',root/'run'],check=True)
            compile((root/'desktop.txt').read_text(),'peer','exec')
            self.assertEqual((root/'peer.py').read_bytes(), Path(ista_session.__file__).read_bytes())
            text, digest = json.loads((root/'case.json').read_text())
            self.assertIn('Repair helper.py', text)
            self.assertEqual(len(digest), 64)
            longer = workstation.expanded(text)
            self.assertEqual(longer.count('item_'), 800)
            self.assertTrue(longer.startswith(text.split('# helper.py')[0]))
            self.assertTrue(longer.endswith(text.split('# helper.py')[1]))
            self.assertEqual(ista_session.ISTA_PROFILES['ista32'], (32768,probe.OPTIONS['mapped-cold']))
            self.assertEqual(ista_session.ISTA_PROFILES['ista'], (8192,('--ctx-checkpoints','1')))

    def test_evidence_binds_the_changed_function(self):
        data = json.loads((report.ROOT/'capacity.json').read_text())
        with redirect_stdout(StringIO()):
            report.validate(data['trials'], data['reviewed_repair'])
            data['trials'][-1]['repair']['sha256'] = '0'*64
            with self.assertRaisesRegex(ValueError, 'Detached grade'):
                report.validate(data['trials'], data['reviewed_repair'])

    def test_sizes(self):
        class Server:
            @contextmanager
            def http(self, path, body):
                text = body['messages'][0]['content']
                yield BytesIO(json.dumps({'input_tokens':79+13*text.count('item_')}).encode())
        model = Server()
        for k in (2,4,8,16,32):
            model.context = k*1024
            n = probe.fit(model)
            for last in ('BLUE','GOLD'):
                text = probe.source(n,last)
                self.assertEqual(text.count('end = '+last),1)
                self.assertEqual(text.split('middle = JADE')[0].count('item_'),n)
                self.assertIn(model.context - 1024 - probe.count(model,text), range(8,49))

    def test_reject_wrong_route_incomplete_overflow_and_stale_suffix(self):
        ok = dict(complete=True, thought=True, match=True, prompt=7151)
        row = dict(k=8,coding=4,routes=4,four_rows=True,graph_hits=1,repair=dict(ok,match=False),
                   BLUE=ok, GOLD=ok)
        self.assertTrue(probe.capacity(row))  # changed code needs an independent grade
        for failure in (dict(coding=3), dict(routes=5), dict(four_rows=False), dict(graph_hits=0),
                        dict(BLUE=dict(ok,prompt=7200)), dict(GOLD=dict(ok,match=False)),
                        dict(repair=dict(ok,complete=False)), dict(BLUE=dict(ok,thought=False))):
            self.assertFalse(probe.capacity(row | failure))

    def test_review_requires_bound_answer(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/'test.private'
            path.write_text('def page_chunks(pages, limit):\n    return []')
            digest = sha256(path.read_bytes()).hexdigest()
            self.assertIn('return []',review.review(path,digest))
            path.write_text('changed')
            with self.assertRaises(ValueError):
                review.review(path,digest)
