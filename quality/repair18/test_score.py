from unittest import TestCase

from quality.repair18 import report, score


def pair(name, checks=('wrong', 'pass', 'pass'), second=('pass',)*3, seconds=1):
    rows = []
    for arm, results, cost in [('plain', checks, 1), ('examples', second, seconds)]:
        rows.append(dict(name=name, arm=arm, wall_s=cost, grade_s=.01, tokens=10,
                         status='pass' if set(results) == {'pass'} else 'wrong',
                         checks=list(results), finish='stop'))
    return rows


class TestRepairGrading(TestCase):
    def test_single_statement(self):
        for bad in ['return', 'x', 'return x; return 2', 'return (x:=3)',
                    'return lambda: x', 'return x\nprint(1)', 'return 0\n    pass']:
            self.assertIsNone(score.source('fn', 'x', bad))
        fence = chr(96)*3
        self.assertEqual(score.source('fn', 'x', f'{fence}python\nreturn x+1\n{fence}'),
                         'def fn(x):\n    return x+1')

    def test_public_only(self):
        rows = pair('hidden', ('pass','pass','wrong')) + pair('good', ('pass',)*3, ('wrong',)*3)
        result = report.compare(rows)
        retry = result['summary']['retry']
        self.assertEqual(retry['false_pass'], ['hidden'])
        self.assertEqual(retry['requests'], 2)
        self.assertEqual(retry['solves'], 1)
        self.assertFalse(result['meets_numeric_gate'])

    def test_strict_cost_and_counts(self):
        rows = pair('x') + pair('y')
        self.assertTrue(report.compare(rows)['meets_numeric_gate'])
        self.assertFalse(report.compare(pair('x'))['meets_numeric_gate'])
        self.assertFalse(report.compare(pair('x', seconds=1.1) + pair('y'))['meets_numeric_gate'])
        self.assertFalse(report.compare(pair('x', ('NameError',)*3) + pair('y'))['meets_numeric_gate'])
        rows[1].update(finish='length', status='cutoff', checks=[])
        comparison = report.compare(rows + pair('z'))
        self.assertEqual(comparison['review_required'], ['x'])
        self.assertFalse(comparison['meets_numeric_gate'])

    def test_replay_screen(self):
        self.assertFalse(report.compare(report.read('development'))['meets_numeric_gate'])


class TestBoundedRetry(TestCase):
    def test_scheduled(self):
        from quality.repair18 import line, single
        tasks, jobs, first = single.design('line')
        self.assertEqual((len(tasks), len(first), len(jobs)), (40, 40, 17))
        self.assertEqual({r['name'] for r in first if not score.visible_pass(r)},
                         {job['name'] for job in jobs})
        self.assertNotIn('stop', line.body('test', 'plain'))
        self.assertEqual(line.body('test', 'examples')['stop'], ['\n'])

    def test_full_rewrite(self):
        import json
        rows = report.read('confirmation') + report.read('complexity')
        result = report.compare(rows)
        self.assertEqual(result, json.loads((report.ROOT/'rewrite.json').read_text()))
        self.assertFalse(result['meets_numeric_gate'])
        self.assertEqual(result['summary']['retry']['cutoffs'], 4)

    def check_record(self, label):
        import json
        from quality.repair18 import single
        tasks, _, _ = single.design(label)
        counts = {t[0]: len(t[4])+len(t[5]) for t in tasks}
        folder = report.ROOT/label
        rows = list(map(json.loads, (folder/'grades.jsonl').read_text().splitlines()))
        for r in rows:
            if r['status'] in ('cutoff', 'format'):
                self.assertEqual(r['checks'], [])
            else:
                self.assertEqual(len(r['checks']), counts[r['name']])
            self.assertEqual(r['status'] == 'pass', set(r['checks']) == {'pass'})
        result = single.replay(label, rows)
        self.assertEqual(result, json.loads((folder/'summary.json').read_text()))
        for mode in ['plain', 'retry']:
            self.assertEqual(sum(result['summary'][mode]['final_status'].values()), len(tasks))
        return result

    def test_newline_screen(self):
        result = self.check_record('line')
        self.assertTrue(result['meets_numeric_gate'])
        self.assertEqual(result['summary']['retry']['solves'], 25)

    def test_replication(self):
        import json
        from quality.repair18 import diagnostic
        result = self.check_record('replication')
        rows = list(map(json.loads, (diagnostic.FOLDER/'grades.jsonl').read_text().splitlines()))
        extra = list(map(json.loads, (diagnostic.FOLDER/'extra.jsonl').read_text().splitlines()))
        self.assertEqual([(r['name'], r['arm']) for _, r in diagnostic.selected(rows)],
                         [(r['name'], r['arm']) for r in extra])
        self.assertEqual(len(extra), result['summary']['retry']['solves'])
        self.assertEqual(diagnostic.summarize(extra), json.loads((diagnostic.FOLDER/'extra.json').read_text()))
        self.assertTrue(result['meets_numeric_gate'])
        self.assertEqual(result['behavioral_candidates'], ['coupon_total', 'invite_pairs', 'tile_hits'])
        self.assertEqual(diagnostic.summarize(extra)['total_after_retry'], 14)
