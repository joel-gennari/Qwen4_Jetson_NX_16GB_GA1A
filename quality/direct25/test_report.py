import json
import unittest
from copy import deepcopy

from quality.direct25.report import ROOT, verify, paired, summary


class Historical(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT/'history.json').read_text())

    def test_pairing(self):
        verify(self.data,'history')
        scores = paired(self.data['rows'])
        self.assertEqual(scores['gained'],['delay_refund'])
        self.assertEqual(scores['lost'],[])
        self.assertEqual(scores['direct']['proposed'],0)
        self.assertEqual(scores['default']['proposed'],1951)

    def test_bad_records(self):
        for changed in [dict(cached=1), dict(proposed=1), dict(route='coding'),
                        dict(prompt_tokens=341), dict(prompt_sha256=''), dict(observed=False),
                        dict(checks=['pass']), dict(status='wrong'), dict(finish='length')]:
            data = deepcopy(self.data)
            data['rows'][1].update(changed)
            with self.assertRaises(ValueError):
                verify(data,'history')
        self.data['rows'].reverse()
        with self.assertRaises(ValueError):
            verify(self.data,'history')

    def test_guard(self):
        for changed in [dict(min_MiB=1199), dict(max_C=75), dict(samples=1)]:
            with self.assertRaises(ValueError):
                verify(dict(self.data,**changed),'history')


class Fresh(unittest.TestCase):
    def test_scores(self):
        data = json.loads((ROOT/'fresh.json').read_text())
        verify(data,'fresh')
        off = paired(data['rows'][:60])
        short = paired(data['rows'][60:])
        self.assertEqual(off['gained'],['plateau','unique_frames'])
        self.assertEqual(off['lost'],[])
        self.assertEqual(short['gained'],[])
        self.assertEqual(short['lost'],['basins','slow_lane'])
        self.assertEqual(short['direct']['status']['format'],1)
        for comparison in [off,short]:
            self.assertEqual(comparison['direct_faster'],0)
            self.assertGreater(comparison['default']['solves_hour'],comparison['direct']['solves_hour'])


class Controls(unittest.TestCase):
    def test_plain(self):
        data = json.loads((ROOT/'plain.json').read_text())
        verify(data,'plain')
        resident = json.loads((ROOT/'history.json').read_text())
        self.assertEqual([r['answer_sha256'] for r in data['rows']],
                         [r['answer_sha256'] for r in resident['rows'] if r['direct']])
        data['rows'][0]['dflash'] = True
        with self.assertRaises(ValueError):
            verify(data,'plain')

    def test_summary(self):
        saved = json.loads((ROOT/'summary.json').read_text())
        self.assertEqual(summary(ROOT),saved)
        small, = saved['small']['calls']
        self.assertTrue(small['same_lab'])
        self.assertFalse(small['same_resident'])
        self.assertEqual(small['status'],'pass')
