import json
import shutil
import subprocess
import tempfile
import unittest

from quality.selective28 import build, report, sweep


class Instrumentation(unittest.TestCase):
    def test_invalid_router(self):
        with self.assertRaises(ValueError):
            build.patch('unsupported')

    @unittest.skipUnless(shutil.which('c++'), 'Needs a local C++ compiler')
    def test_draft_crossing_delimiter(self):
        """Exercise the exact C++ clipping fragment even if a live run never crosses."""
        src = build.patch('\n'.join([
            '            auto & types = task.params.speculative.types;',
            '        int n_draft_max = n_ctx - prompt.n_tokens() - 2;',
            '        { "default_generation_settings", default_generation_settings_for_props },',
            '    server_slot_stats stats;', '        stats = {};',
            '            slot.stats.n_draft_tokens += draft.size();',
            '        const int32_t n_draft_total       = stats.n_draft_tokens;',
            '        slot.generated.append(token_str, result.tok);']))
        clip = src[src.index('if (slot.task->'):src.index('slot.stats.n_draft_tokens +=')]
        harness = """
#include <algorithm>
#include <cassert>
#include <vector>
struct Slot {
    struct { struct { struct { int n_max; } draft; } speculative; } params;
    Slot * task = this;
    int phase_trim = 0;
    std::vector<int> spec_draft_q;
};
int main() {
    for (int cap : {-3, -2, -1}) {
        for (int position = 0; position <= 4; ++position) {
            Slot slot;
            slot.params.speculative.draft.n_max = cap;
            std::vector<int> draft{1, 2, 3, 4};
            if (position < 4) draft[position] = 248069;
            slot.spec_draft_q = draft;
            """ + clip + """
            int retained = cap == -2 ? position : 4;
            assert((int) draft.size() == retained);
            assert(slot.spec_draft_q == draft);
            assert(slot.phase_trim == 4 - retained);
        }
    }
}"""
        with tempfile.TemporaryDirectory() as tmp:
            program = tmp + '/check'
            subprocess.run(['c++', '-std=c++17', '-x', 'c++', '-', '-o', program],
                           input=harness, text=True, check=True)
            subprocess.run([program], check=True)

    def test_order_and_payload(self):
        jobs = [(name, {'seed': 1}) for name in sweep.TASKS]
        requests = list(sweep.schedule(jobs))
        for i, (task, _) in enumerate(jobs):
            group = requests[4*i:4*i+4]
            self.assertEqual([mode for _, mode, _ in group], list(sweep.MODES)[::-1 if i%2 else 1])
            for name, mode, payload in group:
                self.assertEqual(name, task)
                expected = {'seed': 1}
                if mode in ('answer', 'reasoning'):
                    expected['qwen4_phase'] = mode
                self.assertEqual(payload, expected)
        with self.assertRaises(ValueError):
            list(sweep.schedule(jobs[::-1]))

    def test_separate_phases(self):
        row = dict(tokens=45, direct=False, route='edits', cached=0, observed=True,
                   budget=512, rounds=5, proposed=20, accepted=15)
        line = b'phase_id=-2 closes=1 boundary=22 trim=3 before=5,20,15'
        sweep.measure(row, 'answer', line)
        self.assertEqual(row['after'], dict(rounds=0, proposed=0, accepted=0))
        for bad in (line+line, line.replace(b'5,20,15', b'4,16,13'),
                    line.replace(b'22', b'45'), line.replace(b'closes=1', b'closes=2')):
            with self.assertRaises(ValueError):
                sweep.measure(row, 'answer', bad)
        with self.assertRaises(ValueError):
            sweep.measure(row, 'reasoning', line)
        sweep.measure(row, 'reasoning', b'phase_id=-3 closes=1 boundary=22 trim=0 before=0,0,0')
        self.assertEqual(row['after'], dict(rounds=5, proposed=20, accepted=15))


class Evidence(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((report.ROOT/'records.json').read_text())

    def test_evidence(self):
        self.assertEqual(report.summary(self.data), json.loads((report.ROOT/'summary.json').read_text()))

    def test_run_and_control(self):
        for key, value in [('max_C', 75), ('min_MiB', 1199), ('samples', 0)]:
            with self.assertRaises(ValueError):
                report.summary(dict(self.data, **{key: value}))
        self.data['rows'][0]['answer_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'Changed control'):
            report.summary(self.data)

    def test_grading_and_routing(self):
        row = self.data['rows'][1]
        for key, value in [('cached', 1), ('route', 'coding'), ('observed', False), ('grade_s', 0),
                           ('checks', []), ('rounds', 0), ('closes', 0), ('boundary', 0)]:
            with self.subTest(key=key):
                old, row[key] = row[key], value
                with self.assertRaises(ValueError):
                    report.summary(self.data)
                row[key] = old
