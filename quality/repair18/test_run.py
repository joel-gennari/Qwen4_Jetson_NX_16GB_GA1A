import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quality.repair18 import prompts, run


class TestRepairCollection(unittest.TestCase):
    def test_order_and_privacy(self):
        tasks = [('f', 'x', 'increment', 'x', [([0], 1), ([2], 3)], [([981], 982)])] * 2
        jobs = list(prompts.requests(tasks))
        self.assertEqual([j['arm'] for j in jobs], ['plain', 'examples', 'examples', 'plain'])
        self.assertFalse(any('981' in j['text'] for j in jobs))
        self.assertNotIn('assert', jobs[0]['text'])
        self.assertEqual(jobs[1]['text'].count('assert '), 2)

    @patch.object(run, 'read', return_value=[{'is_processing': False}])
    def test_stream(self, _):
        with TemporaryDirectory() as tmp:
            log = Path(tmp)/'log'
            log.touch()
            delta = dict(content='return 1')
            timing = dict(predicted_n=3, predicted_ms=23, cache_n=0, prompt_n=123)

            def stream(*_):
                with log.open('a') as output:
                    print('qwen4_route=edits', file=output)
                data = dict(choices=[dict(delta=delta, finish_reason='stop')], timings=timing)
                return io.BytesIO(('data: ' + json.dumps(data) + '\ndata: [DONE]\n').encode())

            with patch.object(run, 'request', stream):
                self.assertEqual(run.collect({}, log)[0], 'return 1')
                timing['cache_n'] = 1
                with self.assertRaises(RuntimeError):
                    run.collect({}, log)
                delta['reasoning_content'] = 'unexpected'
                with self.assertRaisesRegex(RuntimeError, 'reasoning'):
                    run.collect({}, log)

    def test_fresh_prompt(self):
        from quality.repair18 import rewrite
        jobs = list(rewrite.requests([('f', 'x', 'increment', 'BROKEN', [([0], 1), ([2], 3)], [([981], 982)])]))
        first, retry = (j['text'] for j in jobs)
        self.assertIn('BROKEN', first)
        self.assertNotIn('BROKEN', retry)
        self.assertNotIn('981', retry)
        self.assertNotIn('assert', first)
        self.assertEqual(retry.count('assert '), 2)
        self.assertTrue(all(t.endswith(rewrite.TOOLS) for t in [first, retry]))


class TestPromptHelper(unittest.TestCase):
    def test_matches_experiment(self):
        from quality.repair18 import assist, rewrite
        tasks = rewrite.bank('confirmation')
        expected = {(r['name'], r['arm']): r['text'] for r in rewrite.requests(tasks)}
        for name, params, spec, broken, examples, _ in tasks:
            job = dict(name=name, parameters=params.split(', '), spec=spec,
                       broken=broken, examples=examples)
            for retry, arm in [(False, 'plain'), (True, 'examples')]:
                body = assist.build(json.loads(json.dumps(job)), retry)
                self.assertEqual(body, dict(run.payload(expected[name, arm], 'off'),
                                            presence_penalty=1.5, max_tokens=128, **({'stop': ['\n']} if retry else {})))

    def test_invalid_job(self):
        from quality.repair18.assist import build
        job = dict(name='f', parameters=['a'], spec='test', broken='a', examples=[([], 1), ([1], 1)])
        with self.assertRaises(ValueError):
            build(job, True)
        with self.assertRaises(ValueError):
            build(dict(job, parameters=['for']))
        with self.assertRaises(ValueError):
            build(dict(job, parameters=['a', 'a']))
