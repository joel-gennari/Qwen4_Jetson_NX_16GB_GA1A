"""No user files, no Jetson and no evaluation of proposed Python."""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os import desktop, ista_harness as ista
from ga1a_os.test_ista_harness import QUESTION, PAIR
from ga1a_os.workspace import Workspace


B = PAIR[PAIR.index('EDIT pkg/b.py'):].replace('return 1','return 2')
CASE = 'For input 2 expected 3, observed 2.'


class Corrections(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        home = Path(t.name).resolve()
        resources = ExitStack()
        self.addCleanup(resources.close)
        resources.enter_context(patch.dict('os.environ',HOME=str(home),USERPROFILE=str(home)))
        resources.enter_context(redirect_stdout(StringIO()))
        self.root = home/'test'
        (self.root/'pkg').mkdir(parents=True)
        for name in 'ab':
            (self.root/f'pkg/{name}.py').write_text(f'def {name}():\n    return 0\n')
        (self.root/'caller.py').write_text('total = a() + b()\n')
        self.ws = Workspace(self.root)
        self.link = Mock(live=False,pending=None,prefix=True,paired=True)
        self.session = desktop.Session(self.ws,self.link,Mock(),False)
        self.link.request.side_effect = lambda op,v: v
        self.session.turn('/model ista32')
        self.link.request.reset_mock()

    def try_pair(self,answers,replies=(PAIR,B)):
        self.link.request.side_effect = replies
        with patch('builtins.input',side_effect=answers):
            self.session.turn('/pair pkg/a.py pkg/b.py '+QUESTION)

    def contents(self):
        return tuple(self.ws.read(f'pkg/{n}.py').text[-2] for n in 'ab')

    def test_report_and_fix_one_file(self):
        self.try_pair(['y','y','f',CASE,'y','y','y'])
        self.assertEqual(self.contents(),('1','2'))
        self.assertEqual(self.link.request.call_count,2)
        op,(prompt,mode) = self.link.request.call_args.args
        self.assertEqual((op,mode),('pair','short'))
        self.assertIn(CASE,prompt)
        self.assertIn(QUESTION,prompt)
        self.assertNotIn(CASE,str(self.session.project.history))
        self.assertNotIn(PAIR,str(self.session.project.history))

    def test_deep_pair_and_ultra_correction(self):
        self.session.turn('/think deep')
        self.try_pair(['y','y','y'])
        self.session.turn('/think ultra')
        with patch('builtins.input', side_effect=['y','y']):
            self.session.turn('/pair-fix '+CASE)
        self.assertEqual([c.args[1][1] for c in self.link.request.call_args_list], ['deep', 'ultra'])
        self.assertEqual(self.contents(), ('1', '2'))

    def test_prior_approval_does_not_survive(self):
        for answer in (['y','y','f',CASE,'n'],['y','y','f',CASE,'y','n'],
                       ['y','y','f',CASE,'y','y','n'],['y','f','']):
            self.try_pair(answer)
            self.assertEqual(self.contents(),('0','0'))
            self.assertIsNone(self.ws.undo_preview())

    def test_invalid_delivery_retries_fresh_once(self):
        for failed in ('one block missing',PAIR.replace('return 1','return )')):
            with self.assertRaises(ValueError):
                self.try_pair(['y','r','y'],[failed,failed])
            self.assertNotIn(failed,self.link.request.call_args.args[1][0])
            self.assertEqual(self.contents(),('0','0'))
        self.try_pair(['y','r','y','y','y'],['malformed',PAIR])
        self.assertEqual(self.contents(),('1','1'))

    def test_no_repair_on_replay_or_wrong_scope(self):
        for bad in (PAIR,B.replace('pkg/b.py','caller.py'),B.replace('return 2','return 1'),
                    B.replace('return 2','return )')):
            with self.assertRaises(ValueError):
                self.try_pair(['y','f',CASE,'y'],[PAIR,bad])
            self.assertEqual(self.contents(),('0','0'))

    def test_changed_caller_blocks_reshare(self):
        def choices(label):
            if label.startswith('  Failing input'):
                (self.root/'caller.py').write_text('updated')
                return CASE
            return 'f' if 'Save this change' in label else 'y'
        with self.assertRaises(ValueError):
            self.try_pair(choices)
        self.assertEqual(self.link.request.call_count,1)
        self.assertEqual(self.contents(),('0','0'))

    def test_static_check_has_no_side_effects(self):
        marker = self.root/'untouched'
        proposal = f'open({str(marker)!r},"w").close()'
        snap = self.ws.read('pkg/a.py')
        self.assertFalse(ista.syntax_issue([(snap,proposal)]))
        self.assertFalse(marker.exists())
        self.assertIn('pkg/a.py',ista.syntax_issue([(snap,'break')]))

    def test_post_save_targets_one_file_and_can_undo(self):
        self.try_pair(['y','y','y'])
        first = self.ws.read('pkg/a.py')
        with patch('builtins.input',side_effect=['y','y']):
            self.session.turn('/pair-fix '+CASE)
        self.assertEqual(first,self.ws.read('pkg/a.py'))
        self.assertEqual(self.contents(),('1','2'))
        self.assertEqual(self.link.request.call_count,2)
        self.assertIn(CASE,self.link.request.call_args.args[1][0])
        with self.assertRaisesRegex(ValueError,'No uncorrected'):
            self.session.turn('/pair-fix '+CASE)
        with patch('builtins.input',return_value='y'):
            self.session.turn('/undo')
        self.assertEqual(self.contents(),('1','1'))

    def test_post_save_decline_before_and_after_dispatch(self):
        self.try_pair(['y','y','y'])
        with patch('builtins.input',side_effect=['n','y','n']):
            self.session.turn('/pair-fix '+CASE)
            self.assertEqual(self.link.request.call_count,1)
            self.session.turn('/pair-fix '+CASE)
        self.assertEqual(self.link.request.call_count,2)
        self.assertEqual(self.contents(),('1','1'))
        with self.assertRaisesRegex(ValueError,'No uncorrected'):
            self.session.turn('/pair-fix '+CASE)

    def test_post_save_stale_or_reset_blocks_sharing(self):
        self.try_pair(['y','y','y'])
        (self.root/'caller.py').write_text('external')
        with self.assertRaisesRegex(ValueError,'changed'):
            self.session.turn('/pair-fix '+CASE)
        self.assertEqual(self.link.request.call_count,1)
        self.link.request.side_effect = lambda op,*args: None
        self.session.turn('/new')
        self.assertIsNone(self.session.project.saved_pair)

    def test_post_save_failure_consumes_retry(self):
        self.try_pair(['y','y','y'],[PAIR,'invalid'])
        with patch('builtins.input',return_value='y'),self.assertRaises(ValueError):
            self.session.turn('/pair-fix '+CASE)
        self.assertIsNone(self.session.project.saved_pair)
        self.assertEqual(self.contents(),('1','1'))

    def test_model_switch_drops_pending_correction(self):
        self.try_pair(['y','y','y'])
        self.link.request.side_effect = lambda op,v: v
        self.session.turn('/model qwen4')
        with self.assertRaisesRegex(ValueError,'require /model'):
            self.session.turn('/pair-fix '+CASE)
        self.session.turn('/model ista32')
        with self.assertRaisesRegex(ValueError,'No uncorrected'):
            self.session.turn('/pair-fix '+CASE)

    def test_post_save_target_changed_during_review(self):
        self.try_pair(['y','y','y'])
        def answers(label):
            if 'Save this change' in label:
                (self.root/'pkg/a.py').write_text('external')
            return 'y'
        with patch('builtins.input',side_effect=answers),self.assertRaisesRegex(ValueError,'changed'):
            self.session.turn('/pair-fix '+CASE)
        self.assertEqual(self.ws.read('pkg/a.py').text,'external')
        self.assertIn('return 1',self.ws.read('pkg/b.py').text)
