import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

HERE = Path(__file__).resolve().parent / 'repairs'
sys.path.insert(0, str(HERE))
import report
import run


class Repairs(unittest.TestCase):
    def test_frozen(self):
        report.verify()
        key = json.loads((HERE/'key.json').read_text())
        self.assertEqual(set(key), set(run.TASKS))
        self.assertEqual(set(key), set(report.CASES))
        self.assertEqual(len(key), 12)
        for name,variants in key.items():
            self.assertEqual(run.prompt(name).count('[A: '), 3)
            self.assertEqual(len(variants), 27)
            self.assertEqual(list(variants.values()).count([]), 1)
        self.assertEqual(len(set(run.schedule(False))), 36)
        self.assertEqual(set(run.schedule(False)), set(run.schedule(True)))

    def test_stream(self):
        def stream(patch):
            chunks = [dict(reasoning_content='discard'),dict(content=' '),dict(content=patch)]
            return io.BytesIO(b''.join(b'data: '+json.dumps(dict(
                choices=[dict(delta=d,finish_reason='stop' if i==2 else None)],
                timings={'predicted_n':55,'prompt_n':101})).encode()+b'\n'
                for i,d in enumerate(chunks)))
        result = run.measure(stream('CAB'), time.monotonic())
        self.assertTrue(result['observed'])
        self.assertEqual(result['patch'],'CAB')
        self.assertNotIn('discard',str(result))
        for reply in ('CAB.','<think>ABC','ABC extra','aBC',''):
            self.assertIsNone(run.measure(stream(reply),time.monotonic())['patch'])
        with self.assertRaises(RuntimeError):
            run.measure([],time.monotonic())

    def test_scoring_and_missing_rows(self):
        key = json.loads((HERE/'key.json').read_text())
        rows = []
        for task,budget in run.schedule(False):
            winner = next(k for k,v in key[task].items() if not v)
            rows.append(json.dumps(dict(task=task,budget=budget,phase='first',
                sha256=hashlib.sha256(run.prompt(task).encode()).hexdigest(),
                patch=None if budget==0 else winner,observed=bool(budget),
                first_s=1,wall_s=2,generated=4,finish='length' if budget==512 else 'stop')))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'first.jsonl'
            path.write_text('\n'.join(rows))
            results = report.load(path.parent,'first')
            totals,scores = report.summarize(list(results.values()))
            self.assertEqual(len(scores),12)
            self.assertEqual(totals['invalid'],12)
            self.assertEqual(totals['cutoffs'],12)
            self.assertEqual(totals['unscored'],124)
            path.write_text('\n'.join(rows[:-1]))
            with self.assertRaises(ValueError):
                report.load(path.parent,'first')
