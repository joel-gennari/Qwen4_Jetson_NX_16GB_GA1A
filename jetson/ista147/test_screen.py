import json
import unittest

from ga1a_os.ista_session import ISTA_PROFILES
from jetson.ista147.screen import flags
from jetson.ista147.report import PATH, report, screen


class Native(unittest.TestCase):
    def test_profile(self):
        opts = ISTA_PROFILES['ista64'][1]
        self.assertEqual(flags(opts,64)[:-2],opts)
        self.assertEqual(flags(opts,128)[2:],flags(opts,64)[2:])
        self.assertIn('(32|35|36|33|38|39)',flags(opts,128)[1])
        for bad,k in [(opts,96),(opts[:-2],128),(ISTA_PROFILES['ista32'][1],64)]:
            with self.assertRaises(ValueError):
                flags(bad,k)

    def test_five(self):
        data = json.loads(PATH.with_name('five.json').read_text())
        self.assertEqual(screen(**data)['solved'],8)
        data['rows'][-2]['rate'] = 99
        with self.assertRaises(ValueError):
            screen(**data)

    def test_report(self):
        data = json.loads(PATH.read_text())
        result = report(**data)
        for k in (64,128):
            self.assertEqual(result[k]['total']['tasks'],23)
        for field,value in [('restored',False),('four_rows',False),('min_mib',1199),
                            ('exact',False),('sha256','changed'),('batch',128)]:
            data = json.loads(PATH.read_text())
            for row in data['rows']:
                if field in row:
                    row[field] = value
            with self.assertRaises(ValueError):
                report(**data)
