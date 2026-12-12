"""Validate recorded decisions and case counts without running generated programs."""
import json
from unittest import TestCase
from unittest.mock import patch

from quality.round19 import prepare as p, report


class Replay(TestCase):
    def records(self, label):
        folder = p.ROOT/label
        summary = report.report(label)
        self.assertEqual(summary,json.loads((folder/'summary.json').read_text()))
        n = len(p.bank(label))
        for mode in ('first','control','targeted'):
            result = summary[mode]
            self.assertEqual(result['solves']+len(result['false_passes'])+len(result['flagged']),n)
            self.assertAlmostEqual(result['total_s'],result['request_s']+result['grading_s'],places=3)
        rows = p.read(folder/'first.jsonl')
        self.assertEqual(len(rows), n if label.startswith('projects') else 2*n)
        return summary

    def test_reasoning(self):
        for label in ('logic','logic_check'):
            summary = self.records(label)
            self.assertTrue(summary['numeric_gate'])
            cases = json.loads((p.ROOT/label/'stress.json').read_text())
            self.assertEqual(len(cases), summary['targeted']['solves'])
            self.assertTrue(all(x['checks']==['pass']*3 for x in cases))

    def projects(self, label):
        summary = self.records(label)
        folder = p.ROOT/label
        files = json.loads((folder/'files.json').read_text())
        self.assertEqual(len(files),summary['targeted']['solves'])
        sizes = {t[0]: sum(len(fn[-2])+len(fn[-1]) for fn in t[2:]) for t in p.bank(label)}
        for row in files:
            self.assertEqual(row['cases'], sizes[row['name']])
        layout = json.loads((folder/'layout.json').read_text())
        self.assertEqual(len(layout['details']),len(sizes))
        for method,count in layout['solves'].items():
            self.assertEqual(count,sum(r[method] for r in layout['details']))
        self.assertEqual(layout['gained'],[r['name'] for r in layout['details'] if r['targeted'] and not r['first']])

    def test_development(self):
        self.projects('projects')

    def test_replication(self):
        self.projects('projects_check')

    def transfer(self, label, tasks):
        with patch.object(p,'bank',return_value=tasks):
            self.projects(label)

    def test_harder(self):
        from quality.round19.hard import TASKS
        self.transfer('projects_hard',TASKS)

    def test_history(self):
        from quality.round19.history import TASKS
        self.transfer('projects_history',TASKS)

    def test_feedback(self):
        from quality.round19.feedback_trial import summary
        for label in ('feedback_dev','feedback'):
            folder = p.ROOT/label
            result = summary(label)
            self.assertEqual(result,json.loads((folder/'summary.json').read_text()))
            files = json.loads((folder/'files.json').read_text())
            self.assertEqual(result['correction']['solves'],len(files))
            self.assertEqual(result['gains'], [r['name'] for r in files if r['recovered']])
            self.assertTrue(all(set(r['extra'])=={'pass'} for r in files if r['recovered']))

    def short_scores(self,label):
        from quality.round19.reason_trial import summary
        folder = p.ROOT/label
        result = summary(label)
        self.assertEqual(result,json.loads((folder/'summary.json').read_text()))
        next_rows = p.read(folder/'next.jsonl')
        self.assertTrue(all(r['observed'] and r['limit']==1536 and r['route']=='edits'
                            and r['cached']==0 and r['tokens']<=r['limit'] for r in next_rows))
        files = json.loads((folder/'files.json').read_text())
        self.assertEqual(result['correction']['solves'],len(files))
        self.assertEqual(result['gains'],[r['name'] for r in files if r['recovered']])
        self.assertTrue(all(len(r['extra'])==3 for r in files))

    def test_short_development(self):
        self.short_scores('short_dev')

    def test_short_replication(self):
        from quality.round19.reason_trial import summary
        self.short_scores('reasoning')
        result = summary('reasoning')
        self.assertTrue(result['numeric_gate'])
        self.assertEqual(len(result['gains']),7)
        self.assertEqual(result['losses'],[])
        files = json.loads((p.ROOT/'reasoning'/'files.json').read_text())
        self.assertTrue(all(r['extra']==['pass']*3 for r in files))
