"""Exercise both delivery paths with hand-written synthetic controls only."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from jetson.ista138 import review
from quality import ista137
from quality.ista137 import challenge, test_challenge, test_projects


def controls():
    normal = ista137.verified() | ista137.verified(True)
    for name, (case, job, *_) in (normal | challenge.verified()).items():
        manual = test_projects.repaired if name in normal else test_challenge.files_for
        repaired = manual(case, job, 3)
        blocks = {}
        for module, target in zip((case.first, case.second), job['targets'], strict=True):
            left, old, right = job['files'][target].partition(module.source)
            new = repaired[target][len(left):-len(right)]
            blocks[target] = (f'EDIT {target}\n<<<<<<< SEARCH\n{old.rstrip()}\n'
                              f'=======\n{new.rstrip()}\n>>>>>>> REPLACE')
        yield name, blocks


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = dict(controls())

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        home = patch.dict('os.environ', HOME=tmp.name, USERPROFILE=tmp.name)
        home.start()
        self.addCleanup(home.stop)
        self.rows = []

    def add(self, name='packing', model='ista', budget=512, replies=None):
        edits = self.bank[name]
        if model == 'ista':
            edits = {'both': '\n'.join(edits.values())}
        for target, answer in edits.items():
            index = len(self.rows)
            text = replies.get(target, answer) if replies else answer
            (self.folder / f'{index:02}.private').write_text(text)
            self.rows.append(dict(index=index, model=model, name=name, target=target, finish='stop',
                                  budget=budget, sha256=review.digest(text)))

    def run_review(self, approval=None):
        out = StringIO()
        with redirect_stdout(out):
            review.evaluate(self.folder, self.rows, approval)
        if approval is None:
            self.assertTrue(out.getvalue().splitlines()[-1].startswith('Review digest '))
            return out.getvalue().split()[-1]
        return json.loads(out.getvalue())

    def test_no_grades_or_edits_before_approval(self):
        self.add()
        self.add(model='qwen4')
        with patch.object(review, 'score') as score, patch.object(review, 'apply') as save:
            approval = self.run_review()
            (self.folder / '02.private').write_text('changed')
            with self.assertRaisesRegex(ValueError, 'proposal'):
                self.run_review(approval)
            self.rows[2]['sha256'] = review.digest('changed')
            with self.assertRaisesRegex(ValueError, 'receipts'):
                self.run_review(approval)
            score.assert_not_called()
            save.assert_not_called()

    def test_incomplete_duplicate_or_mixed_budgets(self):
        self.add(model='qwen4')
        self.rows[0]['budget'] = 2048
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self.run_review()
        self.rows[1].update(budget=2048, target=self.rows[0]['target'])
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.run_review()

    def test_no_partial_delivery_or_tool_calls(self):
        first, second = self.bank['packing']
        self.add(model='qwen4', replies={second: self.bank['packing'][first]})
        self.add(model='qwen4', budget=1024, replies={first: 'READ '+first, second: 'SEARCH process'})
        self.add(model='qwen4', budget=2048, replies={first: 'bad'})
        self.rows[-1]['finish'] = 'length'
        self.add(replies={'both': self.bank['packing'][first]})
        self.add(budget=4096, replies={'both': '\n'.join(self.bank['packing'].values()).replace(
            '\n=======\n', '\n=======\nif :\n', 1)})
        with patch.object(review, 'score') as score, patch.object(review, 'apply') as save:
            results = self.run_review(self.run_review())
            self.assertEqual([r['delivery'] for r in results],
                             ['wrong_file', 'read', 'cutoff', 'format', 'syntax'])
            self.assertEqual(results[1]['edits'], ['read', 'search'])
            self.assertEqual(results[2]['edits'], ['format', 'cutoff'])
            self.assertTrue(all(r['visible'] is None and r['result'] is None for r in results))
            score.assert_not_called()
            save.assert_not_called()

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader required')
    def test_all_nine_complete_controls(self):
        for name in self.bank:
            self.add(name)
            self.add(name, model='qwen4', budget=2048)
        results = self.run_review(self.run_review())
        self.assertEqual(len(results), 18)
        for model in ('ista', 'qwen4'):
            group = [r for r in results if r['model'] == model]
            self.assertEqual([r['name'] for r in group], list(self.bank))
            self.assertEqual(sum(r['visible']['total'] for r in group), 1001 + 3 * 207)
            total = 0
            for item in group:
                self.assertEqual(item['delivery'], 'applied')
                self.assertEqual(len(item['answers']), 1 if model == 'ista' else 2)
                self.assertNotIn('feedback', item['visible'])
                self.assertEqual(item['visible']['passed'], item['visible']['total'])
                self.assertTrue(item['result']['solved'])
                total += sum(item['result'][k]['passed'] for k in ('first', 'second', 'caller'))
            self.assertEqual(total, 18262 + 13111)

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader required')
    def test_caller_success_alone_is_not_a_solve(self):
        pair = '\n'.join(self.bank['packing'].values())
        wrong_order = pair.replace('[sums[k] for k in sorted(sums) if sums[k]>0]',
                                   'sorted(v for v in sums.values() if v)')
        self.assertNotEqual(wrong_order, pair)
        self.add(replies={'both': wrong_order})
        item, = self.run_review(self.run_review())
        self.assertEqual(item['delivery'], 'applied')
        self.assertLess(item['visible']['passed'], item['visible']['total'])
        self.assertEqual(item['result']['caller']['status'], 'pass')
        self.assertEqual(item['result']['first']['status'], 'wrong')
        self.assertFalse(item['result']['solved'])
