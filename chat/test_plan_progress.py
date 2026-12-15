"""Exercise module plans through the same checkpoint entry point as the CLI."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from chat import progress as store


def step(name, files, needs=()):
    return dict(id=name, files=files, needs=list(needs), work='Check '+name,
                workflow='Inspect callers', checks=['contract'])


def passed(check):
    return dict(status='passed', evidence={check: 'Reviewed check succeeded'})


class PlanProgress(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, HOME=str(home)))
        self.root = home/'repo'
        self.root.mkdir()
        self.git('init', '-q')
        for f in ('one', 'two', 'three', 'other'):
            (self.root/f).write_text(f+' body')
        self.git('add', '.')
        self.git('commit', '-qm', 'Fixture')
        self.plan = dict(baseline=['old'], integration=['all'], results={},
                         steps=[step('price', ['one']), step('tax', ['one', 'two'], ['price']),
                                step('label', ['three'])])
        self.task = dict(plan=self.plan, goal='Keep API.', rules=['Preserve punctuation.'],
                         pending=False)
        self.generation = None

    def git(self, *args):
        subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.org', *args],
                       cwd=self.root, check=True, env=dict(PATH=os.environ['PATH'], HOME=os.environ['HOME'],
                                                         GIT_CONFIG_NOSYSTEM='1'))

    def call(self, op, data=None):
        write = op in ('save', 'record', 'refresh', 'forget')
        out = store.progress(self.root, 'test', op, data, replace=self.generation if write else None)
        if write and op != 'forget':
            self.generation = out['generation']
        return out

    def record(self, step, key='contract'):
        return self.call('record', dict(pending=False, step=step, result=passed(key)))

    def finish(self):
        self.call('save', self.task)
        self.record('baseline', 'old')
        for step in ('price', 'tax', 'label'):
            self.record(step)
        self.assertTrue(self.record('integration', 'all')['state']['complete'])

    def test_no_shortcut(self):
        with self.assertRaises(ValueError):
            self.call('save', dict(self.task, plan=dict(self.plan, results={'baseline':passed('old')})))
        self.call('save', self.task)
        for op, data in [('save', self.task), ('record', dict(step='tax', result=passed('contract'),
                                                             pending=False)),
                         ('record', dict(step='baseline', result=passed('old'), pending=True))]:
            with self.assertRaises(ValueError):
                self.call(op, data)
        self.assertEqual(self.call('resume')['state']['ready'], ['baseline'])
        self.assertEqual(self.generation, 1)

    def test_file_scope(self):
        original = store._file
        reads = set()

        def observe(root, name, approved, excerpt):
            if approved:
                reads.add(name)
            return original(root, name, approved, excerpt)

        with patch.object(store, '_file', side_effect=observe):
            self.call('save', self.task)
            self.record('baseline', 'old')
            attempt = dict(step='tax', pending=False, current={'one':'one body','two':'two body'})
            with self.assertRaises(ValueError):
                self.call('handoff', attempt)
            self.record('price')
            for current in ({'one':'one'}, dict(attempt['current'], three='three')):
                with self.assertRaises(ValueError):
                    self.call('handoff', dict(attempt, current=current))
            self.assertFalse(reads)
            out = self.call('handoff', attempt)
            self.assertEqual(reads, {'one', 'two'})
            self.assertEqual(out['current'], attempt['current'])
            self.assertIn('Inspect callers', out['next_step'])
            self.assertNotIn('one body', str(self.call('show')))

    def test_changed_files_and_stale_review(self):
        self.finish()
        (self.root/'one').write_text('Edit')
        for op in ('record', 'resume'):
            with self.assertRaisesRegex(ValueError, 'Checkout changed'):
                self.call(op)
        review = self.call('review')
        self.assertEqual(review['invalidated'], ['integration', 'price', 'tax'])
        self.git('add', 'one')
        with self.assertRaises(ValueError):
            self.call('refresh', dict(pending=False, reviewed=review['reviewed']))
        fresh = self.call('review')
        self.assertEqual(fresh['changed'], ['one'])
        state = self.call('refresh', dict(pending=False, reviewed=fresh['reviewed']))['state']
        self.assertFalse(state['complete'])
        self.assertEqual(state['ready'], ['price'])
        self.assertEqual(set(self.call('resume')['task']['plan']['results']), {'baseline', 'label'})

    def test_index_only_and_unstaged_edits_on_separate_steps(self):
        self.finish()
        # Only the mode in the index changes for one. The contents of three change on disk.
        self.git('update-index', '--chmod=+x', 'one')
        (self.root/'three').write_text('Changed independently')
        review = self.call('review')
        self.assertEqual(review['changed'], ['one', 'three'])
        self.assertEqual(review['invalidated'], ['integration', 'label', 'price', 'tax'])
        self.assertFalse(review['reset'])

    def test_unplanned_change_resets_baseline(self):
        self.finish()
        (self.root/'other').write_text('Change outside map')
        review = self.call('review')
        self.assertTrue(review['reset'])
        self.assertEqual(len(review['invalidated']), 5)
        self.assertEqual(self.call('refresh', dict(pending=False, reviewed=review['reviewed']))
                         ['state']['ready'], ['baseline'])

    def test_untracked_or_link_refused(self):
        (self.root/'link').symlink_to(self.root/'one')
        self.git('add', 'link')
        for name in ('link', 'absent'):
            self.plan['steps'][0]['files'] = [name]
            with self.assertRaises(ValueError):
                self.call('save', self.task)
