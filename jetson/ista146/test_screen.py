import json
from pathlib import Path
import tempfile
import unittest

from ga1a_os.ista_session import LONG_PLACEMENT
from jetson.ista146 import bundle, report, screen


class Screen(unittest.TestCase):
    def receipt(self, profile):
        return json.loads((report.ROOT/(profile+'.json')).read_text())

    def test_bundle(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'trial'
            bundle.build(root,'mixed')
            self.assertEqual(json.loads((root/'jobs.json').read_text()),report.control.verified())
            self.assertFalse((root/'grades.json').exists())
            with self.assertRaises(ValueError):
                bundle.build(root,'unknown')

    def test_placement(self):
        opts = (*LONG_PLACEMENT,'--ctx-checkpoints','2')
        self.assertEqual(screen.settings('mixed','keys',opts),(32,512,opts))
        for arm,layers in [('values','32|33|38|39'),('full','32|35|36|33|38|39')]:
            k,batch,flags = screen.settings('capacity',arm,opts)
            self.assertEqual((k,batch),(64,384))
            self.assertIn('('+layers+')',flags[1])
            self.assertEqual(flags[2:],opts[2:])
        with self.assertRaises(ValueError):
            screen.settings('capacity','values',('-ot','other'))

    def test_receipts(self):
        for name in ('mixed','capacity'):
            summary = report.report(**self.receipt(name))
            for item in summary.values():
                self.assertEqual(item['short']['tasks'],20)
                self.assertEqual(item['pairs']['tasks'],3)
                self.assertEqual(bool(item['recall_s']),name=='capacity')

    def test_guardrails(self):
        for target,field,value in [('name','sha256','unseen'),('name','cached',1),
                                   ('kind','tokens',32000),('routes','min_mib',1299),
                                   ('routes','cuda_mib',[]),('key','k',32)]:
            with self.subTest(field=field):
                receipt = self.receipt('capacity')
                next(r for r in receipt['rows'] if target in r)[field] = value
                with self.assertRaises(ValueError):
                    report.report(**receipt)

    def test_allocation(self):
        receipt = self.receipt('mixed')
        receipt['buffers']['0-keys'] = receipt['buffers']['0-values']
        with self.assertRaisesRegex(ValueError,'KV type'):
            report.report(**receipt)

    def test_restoration(self):
        receipt = self.receipt('mixed')
        receipt['rows'].pop()
        with self.assertRaisesRegex(ValueError,'Restore'):
            report.report(**receipt)
