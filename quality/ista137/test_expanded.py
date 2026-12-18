"""Offline verification of the second, expanded caller screen."""
from pathlib import Path
import unittest
from unittest.mock import patch

from quality.ista137 import expanded
from quality.ista137.test_projects import repaired
from quality.ista137.test_challenge import files_for


class Grid(unittest.TestCase):
    def test_disjoint_manifests(self):
        for challenge,count in [(False,1001),(True,486)]:
            values = expanded.freeze(challenge)
            self.assertEqual(expanded.manifest(challenge),values)
            self.assertEqual(sum(v['total'] for v in values.values()),count)

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(),'Restricted Mac grader required')
    def test_full_and_one_sided_controls(self):
        for challenge,control in [(False,repaired),(True,files_for)]:
            bank,_ = expanded.bank(challenge)
            for name,(case,job,_,_) in bank.items():
                for mask in range(4):
                    with self.subTest(name=name,mask=mask):
                        visible = expanded.verify(name,control(case,job,mask),challenge)
                        self.assertEqual(visible['passed']==visible['total'],mask==3)
                        self.assertEqual(bool(visible['feedback']),mask!=3)

    def test_timeout_localisation(self):
        examples = [([[[n,1]],2],3) for n in range(90)]
        with patch.object(expanded,'restricted',return_value=['pass']) as check:
            feedback = expanded.diagnostic('',examples,['timeout']*90)
            self.assertNotIn('process(',feedback)
            self.assertEqual(check.call_count,32)
        with patch.object(expanded,'restricted',side_effect=[['pass'],['resource-limit']]):
            feedback = expanded.diagnostic('',examples,['resource-limit']*90)
            self.assertIn('process([[7, 1]], 2) expected 3',feedback)

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(),'Restricted Mac grader required')
    def test_intermediate_contract_even_when_caller_ignores_order(self):
        bank,_ = expanded.bank(True)
        for name,(case,job,_,_) in bank.items():
            for mask in range(4):
                with self.subTest(name=name,mask=mask):
                    files = files_for(case,job,mask)
                    result = expanded.components(name,files)
                    self.assertEqual(result['total'],207)
                    self.assertEqual(result['passed']==207, mask==3)
                    self.assertEqual(bool(result['feedback']),mask!=3)
        case,job,_,_ = bank['packing']
        files = files_for(case,job,3)
        key = job['targets'][0]
        source = files[key]
        before,_,rest = source.partition('def shipment_weights(rows):')
        end = job['files'][key].split(case.first.source,1)[1]
        self.assertTrue(rest.endswith(end))
        files[key] = (before + 'def shipment_weights(rows):\n'
                      '    totals = {}\n'
                      '    for code, value in rows:\n'
                      '        totals[code] = totals.get(code,0) + value\n'
                      '    return sorted(v for v in totals.values() if v)\n' + end)
        self.assertFalse(expanded.verify('packing',files,True)['feedback'])
        self.assertIn('shipment_weights',expanded.components('packing',files)['feedback'])
