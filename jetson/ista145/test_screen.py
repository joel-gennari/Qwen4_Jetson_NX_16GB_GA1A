import json
from pathlib import Path
import tempfile
import unittest

from jetson.ista145 import bundle, report


class Screen(unittest.TestCase):
    def setUp(self):
        self.receipt = json.loads((report.ROOT/'comparison.json').read_text())

    def test_bundle(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'trial'
            bundle.build(root)
            self.assertEqual(json.loads((root/'jobs.json').read_text()),report.control.verified())
            self.assertFalse((root/'grades.json').exists())

    def test_receipt(self):
        summary = report.report(**self.receipt)
        self.assertEqual(set(summary),{256,320,384,512})
        for batch,item in summary.items():
            self.assertEqual(item['short']['tasks'],20)
            self.assertEqual(item['pairs']['tasks'],3)
            self.assertEqual(bool(item['recall_s']),batch in (320,384))

    def test_guardrails(self):
        for target,field,value in [('name','sha256','unseen'),('name','cached',1),
                                   ('kind','tokens',32000),('routes','min_mib',1299),
                                   ('routes','graph_hits',0),('cache','k',32)]:
            with self.subTest(field=field):
                row = next(r for r in self.receipt['rows'] if target in r)
                old,row[field] = row[field],value
                with self.assertRaises(ValueError):
                    report.report(**self.receipt)
                row[field] = old

    def test_effective_batch(self):
        self.receipt['buffers']['0-320'] = self.receipt['buffers']['0-384']
        with self.assertRaisesRegex(ValueError,'Effective batch'):
            report.report(**self.receipt)

    def test_restoration(self):
        self.receipt['rows'].pop()
        with self.assertRaisesRegex(ValueError,'Restore'):
            report.report(**self.receipt)
