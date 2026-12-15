import unittest

from jetson.speed70 import bundle, report


class Reference(unittest.TestCase):
    def test_inputs(self):
        cases = bundle.cases()
        self.assertEqual(sum(row['predicted_n'] for row in cases), 5647)
        self.assertTrue(all(row['task'][2] == 1536 and row['finish'] == 'stop' for row in cases))

    def test_pooled(self):
        rows = [dict(case=r['task'][0], route='coding', finish='stop', total_s=4,
                     timings=dict(cache_n=0,predicted_n=100,predicted_ms=1000 if i%2 else 3000),
                     different=['sha256'] if i == 0 else []) for i,r in enumerate(bundle.cases())]
        guard = [dict(max_C=46,available_MiB=2000)]*2
        s = report.summary(rows,guard)
        self.assertEqual(s['combined']['generation_tps'],50)
        self.assertEqual(s['combined']['wall_tps'],25)
        self.assertEqual(s['differences'],{'stock':['sha256']})
        with self.assertRaises(ValueError):
            report.summary(rows[::-1],guard)
        rows[2]['timings']['cache_n'] = 1
        with self.assertRaises(ValueError):
            report.summary(rows,guard)
