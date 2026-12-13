import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quality.adaptive29 import build, cases, prepare, sweep


class Runner(unittest.TestCase):
    def test_private_job(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder)/'job'
            prepare.prepare(dest)
            expected = 'd4f05bfb6f97fe62e1bffd996bbffee1cc50926bf42d432104ea05f18f8bfe39'
            self.assertEqual(hashlib.sha256((dest/'requests.json').read_bytes()).hexdigest(), expected)
            requests = json.loads((dest/'requests.json').read_text())
            self.assertEqual(len(requests), 12)
            self.assertIn('qwen4_prompt_peak', (dest/'client.py').read_text())
            self.assertIn('tune/monitor.py', (dest/'run').read_text())
            self.assertIn('"$d/probes.py"', (dest/'run').read_text())
            with self.assertRaises(FileExistsError):
                prepare.prepare(dest)

    def test_balanced_order(self):
        jobs = list(cases.fresh())
        rows = list(sweep.schedule(jobs))
        self.assertEqual(len(rows), 72)
        for i, (name, request) in enumerate(jobs):
            chosen = [(w, d) for n, body, w, d in rows if name == n and body == request]
            self.assertEqual(set(chosen), {(w,d) for w in (None,128,'auto') for d in (True,False)})
            self.assertEqual(chosen if i%2 == 0 else chosen[::-1], [(w,d) for _,_,w,d in rows[:6]])
            self.assertFalse(request['cache_prompt'])
            self.assertEqual(request['temperature'], 0)
            self.assertEqual(request['seed'], 1)
            self.assertEqual(request['presence_penalty'], 1.5)
            self.assertNotIn('qwen4_prompt_batch', request)
        history = list(sweep.schedule([(name, {}) for name in sweep.HISTORY]))
        self.assertEqual(len(history), 8)
        self.assertEqual([r[2:] for r in history[4:]], list(reversed(sweep.FIXED)))

    def test_pinned_patch(self):
        with self.assertRaises(ValueError):
            build.patch('unexpected')
        src = '\n'.join((
            '            auto & types = task.params.speculative.types;',
            '        int n_draft_max = n_ctx - prompt.n_tokens() - 2;',
            '        { "default_generation_settings", default_generation_settings_for_props },',
            '    server_slot_stats stats;', '        stats = {};',
            '            slot.stats.n_draft_tokens += draft.size();',
            '        const int32_t n_draft_total       = stats.n_draft_tokens;',
            '                    // add prompt tokens for processing in the current batch',
            'while (slot.prompt.n_tokens() < slot.task->n_tokens() && batch.size() < n_batch)',
            'const int tail = slot.task->n_tokens() > 2048 ? 128 : n_ubatch;',
            'const bool near_prompt_end = slot.task->n_tokens() < slot.prompt.n_tokens() + n_ubatch;',
            '                    const auto n_tokens_cur = batch.size() - n_tokens_prev;',
            '        auto res = std::make_unique<server_task_result_cmpl_final>();'))
        changed = build.patch(src)
        self.assertIn('count > 128 && count <= 512', changed)
        self.assertIn('task.params.cache_prompt = false', changed)
        self.assertIn('batch.size() < prompt_end', changed)
        self.assertIn('qwen4_prompt_peak', changed)
        self.assertIn('n_draft_max = std::min(n_draft_max, cap)', changed)
        with self.assertRaises(ValueError):
            build.patch(src.replace('n_ubatch', 'other'))

    def test_auto_and_negative_controls(self):
        row = dict(request='auto', budget=0, observed=False, direct=False, processed=385, prompt_tokens=385,
                   batch=128, chunks=5, largest=128, cached=0, proposed=18, accepted=8,
                   rounds=4, peak=5, prompt_ms=10, route='edits')
        sweep.check(row)
        for change in (dict(batch=1024), dict(chunks=3), dict(largest=129), dict(accepted=20), dict(cached=1),
                       dict(direct=True), dict(processed=381), dict(route='coding'), dict(observed=True)):
            with self.assertRaises(ValueError):
                sweep.check(dict(row, **change))
        for size, limit in [(128,1024), (129,128), (512,128), (513,1024), (22000,1024)]:
            sweep.check(dict(row, processed=size, prompt_tokens=size, batch=limit, chunks=(size+127)//128))


class Historical(unittest.TestCase):
    def test_controls_and_physical_width(self):
        from quality.adaptive29.report import comparison, records, ROOT
        result = comparison(records(ROOT, 'history'), 'history')
        self.assertTrue(result['physical_128_match'])
        for mode in ('drafting', 'direct'):
            self.assertEqual(result[mode]['128']['gained'], ['spare_keys_shelf'])
            self.assertEqual(result[mode]['128']['lost'], [])
            self.assertEqual(result[mode]['default']['chunks'], 6)
            self.assertEqual(result[mode]['128']['chunks'], 10)

    def test_reject_modified_measurements(self):
        from quality.adaptive29.report import verify, records, ROOT
        for change in (dict(prompt_sha256='changed'), dict(answer_sha256='changed'), dict(checks=[]),
                       dict(cached=1), dict(batch=128), dict(grade_s=0), dict(prompt_ms=-1)):
            data = records(ROOT, 'history')
            data['rows'][0].update(change)
            with self.assertRaises(ValueError):
                verify(data, 'history')
        for change in (dict(min_MiB=1199), dict(max_C=75), dict(samples=2)):
            with self.assertRaises(ValueError):
                verify(dict(records(ROOT, 'history'), **change), 'history')


class Evidence(unittest.TestCase):
    def test_fresh_and_summary(self):
        from quality.adaptive29.report import records, summary, ROOT
        data = summary()
        self.assertEqual(data, records(ROOT, 'summary'))
        self.assertEqual(data['fresh']['auto_mismatches'], [])
        for mode in ('drafting', 'direct'):
            for setting in ('default', '128', 'auto'):
                arm = data['fresh'][mode][setting]
                self.assertEqual(arm['requests'], 12)
                self.assertEqual(arm['solves'] + len(arm['missed']), 12)

    def test_cache_controls(self):
        from quality.adaptive29.probes import verify
        from quality.adaptive29.report import records, ROOT
        rows = records(ROOT, 'probes')
        verify(rows)
        for change in (dict(cached=1), dict(batch=512), dict(largest=129), dict(chunks=0)):
            with self.assertRaises(ValueError):
                verify(rows[:-1] + [dict(rows[-1], **change)])

    def test_incomplete_or_reordered(self):
        from quality.adaptive29.report import verify, records, ROOT
        data = records(ROOT, 'fresh')
        rows = data['rows']
        for replacement in [rows[:-1], rows[::-1], [dict(rows[0], cached=1)] + rows[1:]]:
            with self.assertRaises(ValueError):
                verify(dict(data, rows=replacement), 'fresh')
