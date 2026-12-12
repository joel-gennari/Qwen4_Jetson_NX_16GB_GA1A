import unittest
from quality.switch24.build import patch


class Build(unittest.TestCase):
    def test_reject_changed_revision(self):
        with self.assertRaises(ValueError):
            patch('wrong input')

    def test_patch(self):
        src='\n'.join(['            auto & types = task.params.speculative.types;',
                       '        int n_draft_max = n_ctx - prompt.n_tokens() - 2;',
                       '        { "default_generation_settings", default_generation_settings_for_props },',
                       '    server_slot_stats stats;', '        stats = {};',
                       '            slot.stats.n_draft_tokens += draft.size();',
                       '        const int32_t n_draft_total       = stats.n_draft_tokens;'])
        result=patch(src)
        self.assertIn('cap = -1;',result)
        self.assertIn('depth.get<int64_t>() > 4',result)
        self.assertIn('n_draft_max = std::min(n_draft_max, cap)',result)
        self.assertIn('qwen4_depth_max',result)

    def test_frozen(self):
        from quality.switch24.client import job, verdict, SCHEDULE
        self.assertEqual(len(SCHEDULE),6)
        self.assertEqual([n for _,n in SCHEDULE],[None,0,0,None,None,0])
        for i,n in SCHEDULE:
            a=job(i,n,True)
            b=job(i,n,False)
            if n is not None:
                self.assertEqual(a.pop('qwen4_depth'),0)
                self.assertEqual(b.pop('speculative.n_max'),0)
                self.assertEqual(b.pop('speculative.type'),'none')
            self.assertEqual(a,b)
        self.assertEqual(verdict(0,'[1,2,3,4,5,6,7,8,9,10]'),'pass')
        self.assertEqual(verdict(0,'[true,2,3,4,5,6,7,8,9,10]'),'format')


class Evidence(unittest.TestCase):
    def setUp(self):
        import json
        from pathlib import Path
        folder = Path(__file__).resolve().parents[2] / 'results/2026-12-13/lab-24/switch'
        self.data = json.loads((folder / 'records.json').read_text())
        self.summary = json.loads((folder / 'summary.json').read_text())

    def test_replay(self):
        from quality.switch24.report import summarize
        self.assertEqual(summarize(self.data), self.summary)

    def test_direct_rejects_activity(self):
        from quality.switch24.report import summarize
        row = next(r for r in self.data['private']['rows'] if r['depth'] == 0)
        row['proposed'] = 1
        with self.assertRaisesRegex(ValueError, 'Unexpected draft activity'):
            summarize(self.data)

    def test_invalid_experiment(self):
        import copy
        from quality.switch24.report import summarize
        for key, value in [('same_process', False), ('peak_C', 75), ('min_MiB', 1199)]:
            data = copy.deepcopy(self.data)
            data['private'][key] = value
            with self.assertRaisesRegex(ValueError, 'Run controls'):
                summarize(data)
        self.data['private']['rows'][-1]['proposed'] = 0
        self.data['private']['rows'][-1]['accepted'] = 0
        with self.assertRaisesRegex(ValueError, 'Missing positive control'):
            summarize(self.data)
