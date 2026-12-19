"""Budget isolation, guards and comparison accounting on synthetic inputs."""
from contextlib import contextmanager
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from jetson.ista137 import bundle as original
from jetson.ista138 import bundle, report, study
from quality.ista110.report import require


class Study(unittest.TestCase):
    def test_same_instructions_within_workflow(self):
        old = {j['name']:j for stage in ('first','challenge') for j in original.requests(stage)}
        seen = {}
        count = 0
        for label, (model, budget) in bundle.STAGES.items():
            rows = list(bundle.requests(label))
            projects = 9 if budget in (512, 2048) else 3
            self.assertEqual(len(rows), projects * (2 if model == 'qwen4' else 1))
            for row in rows:
                count += 1
                payload = study.payload(row)
                self.assertEqual(payload.pop('reasoning_budget_tokens'), budget)
                self.assertEqual(payload['max_tokens'], 5120)
                self.assertFalse(payload['cache_prompt'])
                self.assertEqual(payload['presence_penalty'], 0 if model == 'ista' else 1.5)
                self.assertTrue(payload['chat_template_kwargs']['enable_thinking'])
                key = model, row['name'], row['target']
                self.assertEqual(seen.setdefault(key, payload), payload)
                if model == 'ista':
                    self.assertEqual(row['prompt'], old[row['name']]['prompt'])
                    self.assertEqual(row['partial'], 0)
                else:
                    self.assertIn('Fix '+row['target']+' only.', row['prompt'])
                    self.assertIn('Propose exactly one edit', row['prompt'])
                    self.assertEqual(row['partial'], 1)
        self.assertEqual(count, 72)
        self.assertEqual(len(seen), 27)

    def test_bundle(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)/'run'
            bundle.build(root, 'ista1024')
            self.assertEqual({p.name for p in root.iterdir()},
                             {'peer.py','probe.py','trial.py','runner.py','requests.json','run'})
            self.assertEqual(json.loads((root/'requests.json').read_text()),list(bundle.requests('ista1024')))

    def test_private_stream_accounting(self):
        class Model:
            context = 32768
            cached = 0
            thought = 'private test reasoning'

            @contextmanager
            def http(self, path, body):
                if path.endswith('/input_tokens'):
                    yield BytesIO(b'{"input_tokens":3600}')
                    return
                data = []
                for n, delta in [(510, {'reasoning_content':self.thought}), (560, {'content':'reply'})]:
                    timing = dict(predicted_n=n, predicted_ms=1200, prompt_ms=123, prompt_n=3600, cache_n=self.cached)
                    event = dict(timings=timing, choices=[dict(delta=delta, finish_reason='stop' if n==560 else '')])
                    data.append(b'data: '+json.dumps(event).encode())
                yield [*data,b'data: [DONE]']

        row = next(bundle.requests('ista512'))
        model = Model()
        with tempfile.TemporaryDirectory() as d, patch.dict(sys.modules, trial=sys.modules[__name__]):
            path = Path(d)/'reply.private'
            result = study.ask(model, row, path)
            self.assertEqual(result['reasoning_boundary'], 510)
            self.assertNotIn(model.thought, json.dumps(result))
            self.assertEqual(path.read_text(), 'reply')
            path.unlink()
            model.cached = 1
            with self.assertRaises(ValueError):
                study.ask(model, row, path)
            model.cached = 0
            model.thought = ''
            with self.assertRaises(ValueError):
                study.ask(model, row, path)
            self.assertFalse(path.exists())

    def test_incomplete_pair_does_not_score(self):
        rows = [dict(name='tollway', model='qwen4', budget=512, finish='stop', sha256=h) for h in 'ab']
        grade = dict(name='tollway', model='qwen4', budget=512, answers=['a','b'], edits=['applied','format'],
                     verify_ms=1, grade_ms=0, delivery='format', result=None, visible=None)
        self.assertFalse(report.validate_grade(grade, rows, {}, 207))
        for corrupt in [dict(answers=['b','a']),dict(budget=1024),dict(result={}),dict(delivery='applied')]:
            with self.assertRaises(ValueError):
                report.validate_grade(grade | corrupt, rows, {}, 207)

    def test_retry_is_driven_only_by_visible_evidence(self):
        for solved in (False, True):
            grade = dict(delivery='applied', result={'solved':solved}, visible=dict(passed=207,total=207))
            self.assertFalse(bundle.needs_retry(grade))
            grade['visible']['passed'] -= 1
            self.assertTrue(bundle.needs_retry(grade))
        self.assertTrue(bundle.needs_retry(dict(delivery='format', visible=None)))

    def test_unchanged_first_answers(self):
        from jetson.ista137.report import measured, ROOT
        past = {r['name']:r['sha256'] for s in ('first','challenge') for r in measured(ROOT,s)[0]}
        current, _ = report.measured(report.ROOT, 'ista512')
        self.assertEqual({r['name']:r['sha256'] for r in current}, past)

    def test_guard_and_prompt_identity(self):
        label = 'qwen4512'
        old = report.records(report.ROOT, label)
        for offset, change in [(0, {'router':''}), (1, {'batch':512}), (-1, {'min_mib':1100}),
                               (2, {'budget':1024}), (2, {'prompt_sha256':'0'*64}),
                               (2, {'cached':300}), (2, {'reasoning_events':0})]:
            rows = [r.copy() for r in old]
            rows[offset].update(change)
            with patch.object(report, 'records', return_value=rows), self.assertRaises(ValueError):
                report.measured(report.ROOT, label)

    def test_high_budget_extension_is_disjoint(self):
        for label, (model, budget) in bundle.EXTENSION.items():
            complete = list(bundle.requests(model+'4096')) + list(bundle.requests(label))
            control = list(bundle.requests(model+'2048'))
            self.assertEqual(complete, [dict(r, budget=4096) for r in control])

    def test_supervised_replay_rejects_changed_feedback(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            for name in ('ista2048', 'retry4096'):
                for suffix in ('.jsonl', '-grades.json'):
                    shutil.copyfile(report.ROOT/(name+suffix), out/(name+suffix))
            shutil.copyfile(report.ROOT/'retry-inputs.json', out/'retry-inputs.json')
            before = report.supervised(out, ['ista2048'])
            self.assertEqual(before['combined']['requests'], 11)
            self.assertEqual(len(before['combined']['solved']), 9)
            self.assertEqual(before['hard']['requests'], 5)
            self.assertEqual(len(before['hard']['solved']), 3)
            path = out/'ista2048-grades.json'
            initial = json.loads(path.read_text())
            initial[1]['issue_sha256'] = 'a'*64
            path.write_text(json.dumps(initial))
            with self.assertRaisesRegex(ValueError, 'evidence binding'):
                report.supervised(out, ['ista2048'])

    def test_distinguish_verification_from_diagnostic(self):
        diagnostic = json.loads((report.ROOT/'broadcast.json').read_text())
        for label in ('qwen4512','qwen42048'):
            _, grades, _ = report.batches(report.ROOT, [label])
            original, = (g for g in grades if g['name']=='broadcast')
            self.assertEqual(original['result']['second']['status'], 'unsupported')
            self.assertEqual(diagnostic[label]['answers'], original['answers'])
            self.assertEqual(diagnostic[label]['result']['solved'], label=='qwen42048')

    def test_saved_report(self):
        results = report.report()
        self.assertEqual(results, json.loads((report.ROOT/'summary.json').read_text()))
        self.assertEqual(sum(results[label]['combined']['requests'] for label in bundle.STAGES)
                         + results['retry_only']['combined']['requests'], 92)
        for key in ('supervised2048','supervised4096'):
            self.assertEqual(results[key]['combined']['hidden_checks_passed'], 31373)
            self.assertEqual(results[key]['combined']['visible_checks_passed'], 1622)
        self.assertEqual(results['supervised4096']['reused'], ['packing'])
        self.assertEqual(results['supervised4096']['combined']['requests'], 10)
