import json
import unittest

from quality.clarify31.report import OUT, group, report


class Evidence(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((OUT/'run.json').read_text())

    def test_replay(self):
        stats=report(self.data)
        self.assertEqual(stats,json.loads((OUT/'summary.json').read_text()))
        grouped=group(self.data['rows'])
        for warm in (False,True):
            rows=[r for stages in grouped.values() for stage,r in stages.items()
                  if stage in (('check','warm') if warm else ('raw',))]
            total=sum(r['wall_s']+r.get('grade_s',0) for r in rows)
            arm=stats['warm' if warm else 'raw']
            self.assertEqual(arm['total_s'], round(total,3))
            self.assertEqual(arm['fixes_per_hour'],round(3600*len(arm['solved'])/total,2))

    def test_matched_cache(self):
        for task in group(self.data['rows']).values():
            warm=task.get('warm')
            if warm:
                cold=task.get('cold',task['raw'])
                self.assertEqual(warm['prompt_sha256'], cold['prompt_sha256'])
                self.assertEqual(warm['prompt_n']+warm['cache_n'],cold['prompt_n'])

    def test_reject_wrong_prompt_and_missing_measurement(self):
        for field,value in [('prompt_sha256',''),('cache_n',12),('route','invalid')]:
            with self.subTest(field=field):
                first=self.data['rows'][0]
                with self.assertRaises(ValueError):
                    group([dict(first,**{field:value}),*self.data['rows'][1:]])
        with self.assertRaises(ValueError):
            group(self.data['rows'][:-1])
