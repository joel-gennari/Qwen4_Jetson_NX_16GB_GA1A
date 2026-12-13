"""Check the shareable replay against the frozen task list. No model outputs needed."""
import json
from pathlib import Path
import unittest

from quality.decomp45.report import summary
from quality.plan46.report import report
from quality.plan46.tasks import TASKS

DATA = Path(__file__).resolve().parents[2]/'results/2026-12-14/lab-46'


class Evidence(unittest.TestCase):
    def test_primary(self):
        data = json.loads((DATA/'run.json').read_text())
        self.assertEqual(report(data), json.loads((DATA/'summary.json').read_text()))
        for row in data['rows']:
            self.assertEqual(sum(row['checks'].values()),84)
            self.assertEqual(row['status']=='pass',row['checks'].get('pass')==84)

    def test_followup(self):
        data = json.loads((DATA/'followup.json').read_text())
        self.assertEqual(summary(data),data['totals'])
        rows = json.loads((DATA/'run.json').read_text())['rows'] + data['rows']
        for arm, results in data['sensitivity'].items():
            group = {r['id']:r for r in rows if r['arm']==arm}
            self.assertEqual(set(group),{t['id'] for t in TASKS})
            passed = {k for k,r in group.items() if r['status']=='pass'}
            self.assertEqual(len(passed),results['strict'])
            self.assertEqual(len(passed-{'locker','gradient'}),results['other_ten'])
            self.assertEqual(set(results['adjusted']),{'locker','gradient'}-passed)
            self.assertEqual(len(passed)+sum(n==84 for n in results['adjusted'].values()),
                             results['either'])

    def test_only_screen_failures_trigger(self):
        data = json.loads((DATA/'run.json').read_text())
        followup = json.loads((DATA/'followup.json').read_text())
        grouped = {(r['id'],r['arm']):r for r in data['rows']+followup['rows']}
        for task in TASKS:
            key = task['id']
            for arm in 'ACF':
                source = grouped[key,arm]['calls']
                after = grouped[key,arm+'2']['calls']
                screen = (followup['screens'][key] if arm=='F' else data['screens'][key][arm])
                self.assertEqual(screen['answer_sha256'],source[-1]['answer_sha256'])
                self.assertEqual(after[:len(source)],source)
                self.assertEqual(len(after)-len(source),int(screen['checks']!=['pass']*5))
                if len(after)>len(source):
                    self.assertEqual(after[-1]['budget'],1024)
                    self.assertEqual(after[-1]['arm'],arm+'2')
