import json
import unittest

from quality.review27.prepare import request, review
from quality.review27.report import ROOT, match_prompts, totals, verify


class Review(unittest.TestCase):
    def test_prompt(self):
        for budget, limit in [(0, 128), (512, 1536)]:
            name, original, data = request('skyline', 512, 'question', 'candidate', budget)
            self.assertEqual((name, original), ('skyline', 512))
            self.assertEqual(data['messages'], [{'role': 'user', 'content': review('question', 'candidate')}])
            self.assertFalse(data['cache_prompt'])
            self.assertEqual(data['max_tokens'], limit)
            self.assertEqual(data.get('reasoning_budget_tokens', 0), budget)
            self.assertEqual(data['chat_template_kwargs']['enable_thinking'], bool(budget))
            self.assertNotIn('qwen4_depth', data)

    def test_mismatch(self):
        run = json.loads((ROOT/'off.json').read_text())
        row = run['rows'][0]
        run['rows'] = [row]
        job = [(row['name'], 0, 0)]
        verify(run, job)
        for key, value in [('cached', 1), ('observed', True), ('route', 'coding'),
                           ('tokens', 129), ('finish', 'length'), ('checks', [])]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(dict(run, rows=[dict(row, **{key: value})]), job)
        with self.assertRaises(ValueError):
            verify(run, job*2)
        with self.assertRaises(ValueError):
            verify(dict(run, min_MiB=1199), job)

    def test_paired_prompts(self):
        first = json.loads((ROOT/'off.json').read_text())['rows']
        second = json.loads((ROOT/'short.json').read_text())['rows']
        off = {(r['name'], r['first_budget']): r for r in first}
        match_prompts(off, second)
        second[0]['prompt_sha256'] = 'changed'
        with self.assertRaises(ValueError):
            match_prompts(off, second)

    def test_rewrite_accounting(self):
        run = json.loads((ROOT/'off.json').read_text())
        wrong, good = run['rows'][:2]
        self.assertEqual((wrong['status'], good['status']), ('wrong', 'pass'))
        with self.assertRaises(ValueError):
            totals([wrong], [good])
        second = [dict(good, name=wrong['name']), dict(wrong, name=good['name'])]
        score = totals([wrong, good], second)
        self.assertEqual(score['solved'], 1)
        self.assertEqual(score['requests'], 4)
        self.assertEqual(score['gains'], [wrong['name']])
        self.assertEqual(score['losses'], [good['name']])
        self.assertEqual(score['request_grade_s'], round(2*sum(r['wall_s']+r['grade_s'] for r in second), 4))


class Stream(unittest.TestCase):
    def stream(self, budget, observed, cached=0):
        import io
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from quality.review27 import client

        _, _, data = request('skyline', 0, 'problem', 'candidate', budget)
        first = {'choices': [{'delta': {'reasoning_content': 'private' if observed else None}}]}
        last = {'choices': [{'delta': {'content': 'public'}, 'finish_reason': 'stop'}],
                'timings': {'prompt_n': 200, 'predicted_n': 25, 'predicted_ms': 100,
                            'cache_n': cached, 'draft_n': 50, 'draft_n_accepted': 10}}
        body = ''.join('data: '+json.dumps(item)+'\n' for item in (first, last))
        with TemporaryDirectory() as tmp:
            log = Path(tmp)/'log'
            log.write_text('qwen4_route=coding\n')

            def send(path, values=None):
                if path == 'slots':
                    return io.BytesIO(b'[{"is_processing":false, "n_ctx":32768}]')
                self.assertEqual(values, data)
                with log.open('a') as stream:
                    print('qwen4_route=edits', file=stream)
                return io.BytesIO(body.encode())

            with patch.object(client, 'request', side_effect=send):
                return client.collect(log, data)

    def test_reasoning_signal_only(self):
        answer, row = self.stream(512, True)
        self.assertTrue(row['observed'])
        self.assertEqual(answer, 'public')
        self.assertNotIn('private', json.dumps(row))
        self.assertNotIn('public', json.dumps(row))

    def test_unexpected_reasoning_or_cache(self):
        for args in [(0, True), (512, False), (0, False, 1)]:
            with self.subTest(args=args), self.assertRaises(RuntimeError):
                self.stream(*args)
