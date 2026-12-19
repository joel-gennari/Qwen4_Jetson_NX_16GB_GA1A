"""Synthetic model switching, consent boundaries, paired saves and failure recovery."""
from contextlib import contextmanager, redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os import desktop, harness, ista_harness as ista, ista_session, project, terminal
from ga1a_os.workspace import Workspace


QUESTION = 'Fix pkg/a.py and pkg/b.py together. Keep caller.py unchanged.'
PAIR = '\n'.join(f'EDIT pkg/{name}.py\n<<<<<<< SEARCH\n    return 0\n=======\n    return 1\n>>>>>>> REPLACE'
                 for name in 'ab')


class Switch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        env = patch.dict('os.environ',HOME=str(home),USERPROFILE=str(home))
        env.start()
        self.addCleanup(env.stop)
        self.root = home/'example'
        (self.root/'pkg').mkdir(parents=True)
        for name in 'ab':
            (self.root/f'pkg/{name}.py').write_bytes(f'def {name}():\r\n    return 0\r\n'.encode())
        self.context = self.root/'caller.py'
        self.context.write_text('x = a() + b()\n')
        (self.root/'other.py').write_text('LOCAL_ONLY')
        self.ws = Workspace(self.root)
        self.link = Mock(live=False,pending=None,prefix=True,paired=True)
        self.link.request.side_effect = lambda op,data=None: data if op=='model' else PAIR
        self.session = desktop.Session(self.ws,self.link,Mock(),False)
        self.out = StringIO()
        sink = redirect_stdout(self.out)
        sink.__enter__()
        self.addCleanup(sink.__exit__,None,None,None)

    def contents(self):
        return [(self.root/f'pkg/{name}.py').read_bytes() for name in 'ab']

    def choose(self, profile='ista32'):
        self.session.turn('/model '+profile)
        self.assertIs(self.session.harness,ista)
        self.assertIs(type(self.session.project),ista.Project)
        self.link.request.reset_mock()

    def test_trusted_automatic_pair_and_undo(self):
        from ga1a_os.folder_trust import Grant
        grant = Grant(self.ws)
        grant.remember()
        self.session = desktop.Session(self.ws, self.link, Mock(), False, grant=grant)
        original = self.contents()
        self.choose()
        with patch('builtins.input', side_effect=AssertionError):
            self.session.turn(QUESTION)
            self.assertEqual(self.contents(), [item.replace(b'0', b'1') for item in original])
            self.session.turn('/undo')
            self.session.turn('/undo')
        self.assertEqual(self.contents(), original)

    def test_tor_pair_requires_both_save_approvals(self):
        self.choose()
        (self.root/'TOR.md').write_text('# Tor\n')
        before = self.contents()
        with patch('builtins.input', side_effect=['y','n']) as ask:
            self.session.turn('/tor')
            self.session.turn(QUESTION)
        self.assertEqual(ask.call_count,2)
        self.assertTrue(all('Save this change' in c.args[0] for c in ask.call_args_list))
        self.assertEqual(before,self.contents())

    def test_offered_pair_and_preserved_original(self):
        orig = self.contents()
        self.assertIs(self.session.harness,harness)
        self.choose()
        with patch('builtins.input',return_value=''):
            self.session.turn(QUESTION)
        self.link.request.assert_not_called()
        self.assertEqual(self.contents(),orig)
        with patch('builtins.input',side_effect=['y','y','y','y']):
            self.session.turn(QUESTION)
        op, (prompt,mode) = self.link.request.call_args.args
        self.assertEqual((op,mode),('pair','short'))
        self.assertIn('All three files are included in full.',prompt)
        self.assertNotIn('LOCAL_ONLY',prompt)
        self.assertEqual(self.contents(),[b.replace(b'0',b'1') for b in orig])
        self.assertEqual(self.context.read_text(),'x = a() + b()\n')
        with patch('builtins.input',return_value='y'):
            self.session.turn('/undo')
            self.assertEqual(self.contents()[1],orig[1])
            self.session.turn('/undo')
        self.assertEqual(self.contents(),orig)
        self.assertIsNone(self.ws.undo_preview())
        self.session.turn('/model qwen4')
        self.assertIs(self.session.harness,harness)
        self.assertIs(type(self.session.project),project.Project)
        self.assertEqual(self.session.project.history,[])
        with self.assertRaises(ValueError):
            self.session.turn('/pair pkg/a.py pkg/b.py Fix both.')
        with patch('builtins.input',side_effect=['y']),self.assertRaises(ValueError):
            self.session.turn(QUESTION)
        op, (prompt,_) = self.link.request.call_args.args
        self.assertEqual(op,'project')
        self.assertIn('Propose exactly one edit',prompt)
        self.assertEqual(self.contents(),orig)

    def test_explicit_pair_on_8k_and_decline(self):
        self.choose('ista')
        text = '/pair pkg/a.py pkg/b.py Fix both, referencing caller.py.'
        orig = self.contents()
        for answers in (['n'],['y','n'],['y','y','n']):
            with patch('builtins.input',side_effect=answers):
                self.session.turn(text)
            self.assertEqual(self.link.request.call_count,int(len(answers)>1))
            self.link.request.reset_mock()
            self.assertEqual(self.contents(),orig)
            self.assertIsNone(self.ws.undo_preview())
            self.assertFalse(self.session.project.history)

    def test_changed_during_approval(self):
        orig = self.contents()
        self.choose()
        def answer(label):
            if 'Save this change to pkg/b.py' in label:
                self.context.write_text('other work')
            return 'y'
        with patch('builtins.input',side_effect=answer),self.assertRaises(ValueError):
            self.session.turn(QUESTION)
        self.assertEqual(self.contents(),orig)
        self.assertEqual(self.context.read_text(),'other work')

    def test_second_failure_and_concurrent_first_write(self):
        self.choose()
        for external in (False,True):
            orig = self.contents()
            save = self.ws.apply
            def fail(snapshot, revised, **opts):
                if snapshot.name=='pkg/b.py':
                    if external:
                        (self.root/'pkg/a.py').write_bytes(b'CONCURRENT')
                    raise OSError('Disk unavailable')
                return save(snapshot,revised,**opts)
            with patch.object(self.ws,'apply',side_effect=fail),patch('builtins.input',return_value='y'):
                with self.assertRaisesRegex(ValueError,'Inspect both' if external else 'Restored'):
                    self.session.turn(QUESTION)
            self.assertEqual(self.contents(),[b'CONCURRENT',orig[1]] if external else orig)

    def test_off_pending_and_read_only(self):
        self.choose()
        self.session.turn('/think off')
        with self.assertRaisesRegex(ValueError,'standard'):
            self.session.turn(QUESTION)
        self.link.pending = 'short'
        with self.assertRaisesRegex(ValueError,'pending'):
            self.session.turn(QUESTION)
        for q in ('Explain pkg/a.py and pkg/b.py', 'Fix pkg/a.py using pkg/b.py',
                  'Fix pkg/a.py and pkg/b.py but do not edit them.'):
            self.assertIsNone(ista.requested_pair(q))
        with self.assertRaises(ValueError):
            ista.requested_pair('Fix pkg/a.py and pkg/b.py and caller.py')

    def test_ambiguous_or_incomplete_inputs(self):
        self.choose()
        for targets in [('pkg/a.py','pkg/a.py'),('pkg/a.py','../else.py'),('a.py','b.py')]:
            with self.assertRaises(ValueError):
                ista.inputs(self.ws,targets,QUESTION)
        self.context.write_text('big\n'*5000)
        with patch('builtins.input',return_value='y'),self.assertRaisesRegex(ValueError,'20,000'):
            self.session.turn(QUESTION)
        self.link.request.assert_not_called()

    def test_wrong_file_duplicate_and_malformed(self):
        parts = ista.inputs(self.ws,ista.requested_pair(QUESTION),QUESTION)
        for answer in (PAIR.replace('pkg/b.py','caller.py'),PAIR+'\n'+PAIR,
                       PAIR.split('\nEDIT')[0], 'extra\n'+PAIR, PAIR+'\nmore',PAIR.replace('return 1','return 0')):
            with self.assertRaises(ValueError):
                ista.parse_pair(self.ws,parts,answer)

    def test_transport_scope(self):
        calls = []
        @contextmanager
        def http(path,body):
            if path.endswith('input_tokens'):
                yield BytesIO(json.dumps({'input_tokens':3750}).encode())
            else:
                calls.append(body)
                yield BytesIO()
        body = terminal.request_body([],QUESTION,False,'short')
        for count,libs in [(8192,ista_session.LIBS),(32768,(*ista_session.LIBS[:-1],ista_session.REPAIR_ROUTER))]:
            model = ista_session.Ista(None,None,terminal,count,libs)
            model.http = http
            model.last_scope = 'project'
            list(model.transport(None,'',body,scope='pair',repair='pair'))
            self.assertEqual(calls[-1]['presence_penalty'],0.0)
            self.assertFalse(calls[-1]['cache_prompt'])
            self.assertEqual(calls[-1]['reasoning_budget_tokens'],512)
            with self.assertRaises(ista_session.SwitchError):
                list(model.transport(None,'',body,scope='chat',repair='pair'))
            list(model.transport(None,'',body,scope='project'))
            self.assertEqual(calls[-1]['presence_penalty'],1.5)

    def test_unconfirmed_resize_retains_active_harness(self):
        self.choose('ista')
        self.session.project.history = [('first','done')]
        with patch.object(self.link,'request',return_value='ista'),self.assertRaises(ConnectionError):
            self.session.turn('/model qwen4')
        self.assertIs(self.session.harness,ista)
        self.assertEqual(self.session.project.history,[('first','done')])
        self.choose('ista32')
        self.assertEqual(self.session.project.history,[])
        self.assertIs(self.session.project.ws,self.ws)
        self.session.turn('/model qwen4')
        self.assertIs(self.session.harness,harness)
        self.assertEqual(self.session.thinking,'off')

    def test_revoked_during_diff(self):
        self.choose()
        orig = self.contents()
        self.session.grant = Mock()
        self.session.grant.saved.side_effect = [True,True,True,False]
        with patch('builtins.input',return_value='y'),self.assertRaisesRegex(ValueError,'Chat only'):
            self.session.turn(QUESTION)
        self.assertEqual(self.contents(),orig)
        self.assertIsNone(self.session.project)

    def test_read_only_requests_stay_out_of_pair(self):
        for suffix in ('Read-only please.', 'No edits.', 'Without modifying anything.'):
            self.assertIsNone(ista.requested_pair(QUESTION+' '+suffix))

    def test_peer_rejects_pair_on_qwen_and_off(self):
        from ga1a_os import desktop_peer
        model = Mock(context=8192)
        model.child.poll.return_value = None
        model.answer.side_effect = lambda *args,**opts: print(PAIR)
        @contextmanager
        def lease(*args):
            yield lambda profile: model
        events = [('pair',['disallowed','short']), ('model','ista'), ('pair',['off','off']),
                  ('pair',['approved','short']), ('model','qwen4')]
        with patch.object(desktop_peer,'ista_session',lease), patch.object(desktop_peer,'send') as send:
            desktop_peer.run(events,Mock(),terminal,Mock(),Mock())
        model.answer.assert_called_once_with([],'approved','short',quiet=True,repair='pair')
        send.assert_any_call('result',PAIR)
        self.assertEqual(sum(c.args[0]=='error' for c in send.call_args_list),2)

    def test_explicit_specialist_keeps_single_edit(self):
        self.choose()
        with patch('builtins.input',return_value='y'),self.assertRaises(ValueError):
            self.session.turn('/plain '+QUESTION)
        op,(prompt,_) = self.link.request.call_args.args
        self.assertEqual(op,'project')
        self.assertIn('Propose exactly one edit',prompt)
        self.assertTrue(prompt.startswith('[User request]'))

    def test_capability_is_cleared_and_checked_before_sharing(self):
        frames = [['ready',True],['selected','ista'],['paired',True],['done',None],
                  ['selected','qwen4'],['paired',False],['done',None]]
        link = desktop.Link(BytesIO(),[json.dumps(f) for f in frames])
        self.assertFalse(link.paired)
        link.request('model','ista')
        self.assertTrue(link.paired)
        link.request('model','qwen4')
        self.assertFalse(link.paired)
        self.choose()
        self.link.paired = False
        with self.assertRaisesRegex(ValueError,'verified'):
            self.session.turn('/pair pkg/a.py pkg/b.py Fix both.')
        self.link.request.assert_not_called()

    def test_agency_and_context_limits(self):
        (self.root/'AGENTS.md').write_text('Use project style.\n')
        targets = ista.requested_pair(QUESTION)
        parts = ista.inputs(self.ws, targets, QUESTION)
        self.assertEqual([p.file.name for p in parts], [*targets,'caller.py','AGENTS.md'])
        for index in range(3):
            (self.root/f'lib{index}.py').write_text('x = 1\n')
        with self.assertRaisesRegex(ValueError,'Too many'):
            ista.inputs(self.ws, targets, QUESTION+' Read lib0.py lib1.py lib2.py.')
        changes = ista.parse_pair(self.ws,parts,PAIR)
        original = self.contents()
        for approval in ((True,False),(False,True),(1,1)):
            with self.assertRaises(ValueError):
                self.ws.apply_pair(changes,[p.file for p in parts],approved=approval)
            self.assertEqual(self.contents(),original)

    def test_single_edit_prompt_unchanged_on_qwen4(self):
        snap = self.ws.read('pkg/a.py')
        parts = [project.Excerpt(snap,1,snap.text)]
        question = 'Fix pkg/a.py'
        with patch.object(ista,'guidance',side_effect=AssertionError('wrong harness')):
            self.link.request.side_effect = None
            self.link.request.return_value = 'No change'
            with patch('builtins.input',return_value='y'):
                self.session.turn(question)
        self.link.request.assert_called_once_with('project',[project.prompt_for(question,parts,[],True),'off'])
