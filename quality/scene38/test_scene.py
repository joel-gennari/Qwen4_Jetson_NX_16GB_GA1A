import json
import unittest

from quality.scene38.report import OUT, normalized, parse, summary


class SceneTests(unittest.TestCase):
    def test_shape_and_anchor(self):
        parts = [[n,'sphere','#ffaa00',.95,height,0,.2,.3,.2,0]
                 for n,height in [('handle',1.75),('bulb',2.08),('cap',2.2)]]
        self.assertEqual(parse(json.dumps(parts),'light'), parts)
        for raw in [json.dumps(parts)[1:-1], '['+','.join('{"name":'+json.dumps(p[0])+',"shape":'+json.dumps(p[1:])[1:-1]+'}' for p in parts)+']']:
            with self.assertRaises(ValueError):
                parse(raw,'light')
            self.assertEqual(normalized(raw,'light'), parts)
        for index,bad in [(0,'kite'),(1,'other'),(2,'red'),(3,.5),(6,0),(9,float('nan'))]:
            p = [row.copy() for row in parts]
            p[0][index] = bad
            with self.assertRaises(ValueError):
                parse(json.dumps(p),'light')

    def test_recorded(self):
        data = json.loads((OUT/'run.json').read_text())
        self.assertEqual(summary(data),json.loads((OUT/'summary.json').read_text()))
        data['rows'][2]['start_s'] = 90
        with self.assertRaises(ValueError):
            summary(data)
