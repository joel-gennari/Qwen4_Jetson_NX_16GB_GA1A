import json
from pathlib import Path
import tempfile
import unittest

from quality.distill64.prepare import build, cases
from quality.distill64.report import OUT, collect, grade, summary
from quality.distill64.workflow import fingerprint, run
from quality.review27.client import digest


class ReportTests(unittest.TestCase):
    def test_whole_response(self):
        for text, want in [(' 01\n', 'pass'), ('**01**','format'), ('```json\n01\n```','format'),
                           ('I think 01', 'wrong'), ('01 or 02', 'wrong'), ('1','wrong')]:
            self.assertEqual(grade(text,'stop','01'), want)
        self.assertEqual(grade('01','length','01'), 'cutoff')

    def test_private_replay(self):
        with tempfile.TemporaryDirectory() as parent:
            work = Path(parent)/'smoke'
            build(work, 'smoke')
            (work/'guard.csv').write_text('max_C,available_MiB\n51,2210\n')
            (work/'exit').write_text('0')
            job, = json.loads((work/'jobs.json').read_text())
            rows, answers = [], []

            def fake(stage, body):
                text = 'signed' if stage == 'interpret' else 'P11'
                row = dict(stage=stage, id=job['id'], prompt_sha256=fingerprint(body),
                           budget=body['reasoning_budget_tokens'], answer_sha256=digest(text),
                           thought=True, cache_n=0, wall_s=2, finish='stop', prompt_n=32,
                           predicted_n=3, route='coding')
                rows.append(json.dumps(row))
                answers.append(json.dumps(text))
                return text, 'stop'

            run(job, fake)
            (work/'rows.jsonl').write_text('\n'.join(rows))
            (work/'answers.private').write_text('\n'.join(answers))
            result = summary(collect(work, 'smoke'))
            self.assertEqual(result['calls'], 5)
            self.assertEqual(result['distilled']['request_s'], 4)
            self.assertEqual(result['both']['all_input_tokens'], 64)
            self.assertEqual(result['direct']['request_s'], 2)
            (work/'answers.private').write_text('\n'.join(answers).replace('signed','different'))
            with self.assertRaises(ValueError):
                collect(work, 'smoke')

    def test_published(self):
        saved = json.loads((OUT/'summary.json').read_text())
        for split in ('smoke', 'dev', 'confirm'):
            data = json.loads((OUT/(split+'.json')).read_text())
            self.assertEqual([r['id'] for r in data['results']], [c['id'] for c in cases(split)])
            self.assertEqual(saved[split], summary(data))

    def test_followups(self):
        from quality.distill64 import screen, reminder
        saved = json.loads((OUT/'summary.json').read_text())
        for name in ('dev','confirm'):
            primary = json.loads((OUT/(name+'.json')).read_text())
            key = name + '-reminder'
            repeat = json.loads((OUT/(key+'.json')).read_text())
            value = reminder.summary(name, repeat)
            self.assertEqual(value, saved[key])
            self.assertEqual(value['reused_interpretations'], len(primary['results']))
            self.assertEqual(value['calls'], sum(len(r['calls']) for r in repeat['results']))
            elapsed = sum(r['calls']['interpret']['wall_s'] for r in primary['results'])
            elapsed += sum(r['calls']['distilled']['wall_s'] for r in repeat['results']
                           if 'distilled' in r['calls'])
            self.assertEqual(value['distilled']['request_s'], round(elapsed, 3))
        stress = json.loads((OUT/'stress.json').read_text())
        value = screen.summary(stress)
        self.assertEqual(value, json.loads((OUT/'stress-summary.json').read_text()))
        self.assertEqual(value['tasks'], 6)
        elapsed = sum(r['calls'][stage]['wall_s'] for r in stress['results']
                      for stage in ('shorten','compact') if stage in r['calls'])
        self.assertEqual(value['compact']['request_s'], round(elapsed, 3))

    def test_both(self):
        from quality.distill64 import both
        saved = json.loads((OUT/'both-summary.json').read_text())
        for name in ('dev','confirm'):
            self.assertEqual(saved[name], both.summary(name))
            data = json.loads((OUT/(name+'-both.json')).read_text())
            self.assertEqual(len(data['results']), 10)
            self.assertTrue(all(list(r['calls']) == ['both'] for r in data['results']))

    def test_full(self):
        from quality.distill64 import full
        saved = json.loads((OUT/'full-summary.json').read_text())
        for name in ('dev','confirm'):
            self.assertEqual(saved[name], full.summary(name))
            data = json.loads((OUT/(name+'-full.json')).read_text())
            for r in data['results']:
                self.assertEqual(set(r['calls']), {'distilled', 'both'})
                self.assertTrue(all(v['budget'] == 1536 for v in r['calls'].values()))

    def test_diagnostic_preserves_strict_failures(self):
        review = json.loads((OUT/'review.json').read_text())
        tasks = [r for name in ('dev','confirm')
                 for r in json.loads((OUT/(name+'.json')).read_text())['results']]
        for arm in ('direct','distilled','both','ideal'):
            misses = [r['id'] for r in tasks if r['calls'][arm]['grade'] != 'pass']
            self.assertCountEqual(review[arm]['delivery'] + review[arm]['content'], misses)

    def test_long_budget(self):
        from quality.distill64 import long_budget
        data = json.loads((OUT/'stress-full.json').read_text())
        saved = json.loads((OUT/'long-budget-summary.json').read_text())
        self.assertEqual(long_budget.summary(data), saved)
        self.assertEqual(len(data['calls']), 12)
        self.assertTrue(all(c['budget']==1536 for c in data['calls']))
