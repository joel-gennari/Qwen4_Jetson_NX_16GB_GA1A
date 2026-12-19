"""Synthetic workstation, owner and loopback fixtures. No Jetson needed."""
from contextlib import contextmanager, redirect_stdout
from io import StringIO, BytesIO
import json
from pathlib import Path
import shlex
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os import desktop, desktop_peer, ista_harness, ista_session as remote, terminal
from ga1a_os.workspace import Workspace


class Choice(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.link = Mock(live=True, pending=None, page='old')
        self.link.read.return_value = (None, None)
        self.link.request.side_effect = lambda op, data=None: data if op == 'model' else None
        self.app = desktop.Session(Workspace(self.root), self.link, Mock(), True)
        self.output = StringIO()
        out = redirect_stdout(self.output)
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)

    def test_choice_and_back(self):
        self.app.turn('/think full')
        self.app.project.history = [('earlier', 'answer')]
        draft = desktop.Draft(self.app)
        for char in range(1,7):
            draft.update(r'\model'[:char])
        self.link.send.assert_not_called()
        with patch('builtins.input', side_effect=['', '2', '1']):
            self.app.turn('/model')
            self.link.request.assert_not_called()
            self.app.turn(r'\model', draft)
            self.assertNotIn('experimental', self.output.getvalue().casefold())
            self.assertIn('Recommended for coding', self.output.getvalue())
            self.assertEqual(self.app.model, 'ista')
            self.assertTrue(self.app.live)
            self.assertEqual(self.app.thinking, 'quick')
            self.assertIsNone(self.link.page)
            self.assertEqual(self.app.project.history, [])
            draft = desktop.Draft(self.app)
            draft.update('A draft')
            draft.cycle_thinking()
            self.assertEqual(draft.thinking, 'short')
            draft.cycle_thinking()
            self.assertEqual(draft.thinking, 'deep')
            draft.cycle_thinking()
            self.assertEqual(draft.thinking, 'quick')
            self.assertEqual(self.link.send.call_args.args[0], 'draft')
            self.app.turn('/think standard')
            for command in ('/think full', '/live checked'):
                with self.assertRaises(ValueError):
                    self.app.turn(command)
            self.app.turn('/plain Hello')
            self.link.request.assert_called_with('chat', ['[User request]\n\nHello', False, 'short', 'Hello'])
            self.app.turn('/model')
        self.assertEqual(self.app.model, 'qwen4')
        self.assertEqual(self.app.thinking, 'full')
        self.assertTrue(self.app.live and self.app.direct)

    def test_cancel_pending_and_failed_preflight(self):
        self.link.pending = 'off'
        with self.assertRaisesRegex(ValueError, 'pending'):
            self.app.turn('/model ista')
        self.link.pending = None
        with self.assertRaises(ValueError):
            self.app.turn('/model other')
        self.link.request.assert_not_called()
        self.link.request.side_effect = ValueError('Busy')
        with self.assertRaisesRegex(ValueError, 'Busy'):
            self.app.turn('/model ista')
        self.assertTrue(self.app.live)
        self.assertEqual(self.app.model, 'qwen4')
        self.assertEqual(self.link.page, 'old')

    def test_peer_separates_histories_and_closes_on_eof(self):
        active = Mock()
        active.child.poll.return_value = None
        seen = []
        def answer(history, text, *args, **kwargs):
            seen.append([x['content'] for x in history])
            history.extend([dict(content=text),dict(content='reply')])
        active.answer.side_effect = answer
        term = Mock(Unavailable=terminal.Unavailable)
        term.answer.side_effect = lambda info, history, text, **kw: answer(history, text)
        lease = Mock()
        @contextmanager
        def start(*args):
            try:
                yield lambda profile: active
            finally:
                lease.close()
        events = [('chat', ['original', True, 'off']), ('model', 'ista'),
                  ('chat', ['specialist', False, 'short', 'plain']), ('project', ['file', 'short']),
                  ('model', 'qwen4'), ('chat', ['more', True, 'off']),
                  ('model', 'ista'), ('chat', ['again', False, 'short'])]
        with patch.object(desktop_peer, 'ista_session', start), patch.object(desktop_peer, 'send') as send:
            desktop_peer.run(events, Mock(), term, Mock(), Mock())
        self.assertEqual(seen, [[], [], [], ['original', 'reply'], ['plain', 'reply']])
        self.assertEqual(lease.close.call_count, 2)
        send.assert_any_call('selected', 'ista')
        send.assert_any_call('selected', 'qwen4')
        compile(shlex.split(desktop.peer_command())[-1], 'ssh-peer', 'exec')

    def test_exact_guided_requests_and_bounded_context(self):
        from quality.ista110.plan import resolve
        from quality.ista131.bundle import tasks, STAGES
        from quality.ista108.client import request
        calls = []
        size = 7168
        @contextmanager
        def http(path, body):
            calls.append(body)
            yield BytesIO(json.dumps({'input_tokens':size}).encode() if path.endswith('tokens') else b'')
        model = remote.Ista(None, None, terminal)
        model.http = http
        questions = [q.prompt for _, stage in STAGES for q in resolve(stage)[0]]
        for question, job in zip(questions, tasks(), strict=True):
            text = ista_harness.ista_message(question)
            list(model.transport(None, '', terminal.request_body([], text, False, 'short')))
            self.assertEqual(calls[-1], request(job))
        size = 7169
        with self.assertRaisesRegex(remote.SwitchError, 'shorten'):
            list(model.transport(None, '', terminal.request_body([], 'abc', False, 'off')))
        self.assertEqual(len(calls), 41)
        self.assertFalse(calls[-1]['chat_template_kwargs']['enable_thinking'])
        self.assertNotIn('reasoning_budget_tokens', calls[-1])

    def test_grow_preserves_modes_and_protections(self):
        self.app.turn('/think full')
        self.app.turn('/model ista')
        self.app.turn('/think off')
        self.app.turn(r'\model 3')
        self.assertEqual(self.app.model, 'ista32')
        self.assertEqual(self.app.thinking, 'off')
        self.assertTrue(self.app.live and self.app.direct)
        self.app.turn('/live off')
        for command in ('/think full', '/live checked', '/doctor'):
            with self.assertRaises(ValueError):
                self.app.turn(command)
        self.app.turn('/model ista')
        self.assertEqual(self.app.thinking, 'off')
        self.app.turn('/model qwen4')
        self.assertEqual(self.app.thinking, 'full')
        self.assertTrue(self.app.live and self.app.direct)

    def test_resize_preserves_only_ista_history(self):
        calls = []
        seen = []
        def answer(history, text, *args, **kwargs):
            seen.append([msg['content'] for msg in history])
            history.extend([dict(content=text),dict(content='ok')])
        def load(profile):
            calls.append(profile)
            model = Mock(context=remote.ISTA_PROFILES[profile][0])
            model.child.poll.return_value = None
            model.answer.side_effect = answer
            return model
        @contextmanager
        def session(*args):
            yield load
            calls.append('restore')
        events = [('model','ista'),('chat',['first',False,'short']),
                  ('model','ista32'),('chat',['more',False,'short']),
                  ('new',None),('model','ista'),('chat',['last',False,'short'])]
        with patch.object(desktop_peer, 'ista_session', session), patch.object(desktop_peer, 'send'):
            desktop_peer.run(events, Mock(), terminal, Mock(), Mock())
        self.assertEqual(calls, ['ista','ista32','ista','restore'])
        self.assertEqual(seen, [[], ['first','ok'], []])

    def test_resize_failure_restores_and_stops(self):
        active = Mock(context=8192)
        active.child.poll.return_value = None
        restored = Mock()
        @contextmanager
        def session(*args):
            yield Mock(side_effect=[active, remote.SwitchError('busy')])
            restored()
        with patch.object(desktop_peer, 'ista_session', session), patch.object(desktop_peer, 'send') as send:
            desktop_peer.run([('model','ista'),('model','ista32'),('chat',['Hi',False,'off'])],
                             Mock(),terminal,Mock(),Mock())
        restored.assert_called_once()
        active.answer.assert_not_called()
        self.assertIn('fatal', [c.args[0] for c in send.call_args_list])
        self.assertNotIn(('selected','ista32'), [c.args for c in send.call_args_list])

    def test_profile_limits_and_launch(self):
        for name, size in [('ista',8192),('ista32',32768)]:
            ctx, options = remote.ISTA_PROFILES[name]
            self.assertEqual(ctx, size)
            command, _ = remote.ista_command(self.root, ctx, options)
            self.assertEqual(command[command.index('-c')+1], str(size))
            self.assertEqual('-ot' in command, name == 'ista32')
            self.assertIn(str(remote.ROOT/remote.DRAFT), command)
            model = remote.Ista(None, None, terminal, ctx)
            requests = []
            @contextmanager
            def http(path, body):
                requests.append(path)
                yield BytesIO(json.dumps({'input_tokens':tokens}).encode() if path.endswith('tokens') else b'')
            model.http = http
            body = terminal.request_body([dict(role='user',content='earlier')], 'more', False, 'short')
            tokens = size - 1024
            list(model.transport(None, '', body))
            for tokens in (tokens+1, 0, True, '123'):
                with self.assertRaises(remote.SwitchError):
                    list(model.transport(None, '', body))
            tokens = 31745
            with self.assertRaises(remote.SwitchError) as exc:
                list(model.transport(None, '', body))
            self.assertNotIn('/model ista32', str(exc.exception))
            self.assertEqual(requests.count('/v1/chat/completions'), 1)

    def test_q8_profile_requires_repair_router_and_preserves_fp16(self):
        engine = Mock()
        router = self.root/remote.REPAIR_ROUTER
        with patch.object(remote, 'ROOT', self.root):
            with self.assertRaises(remote.SwitchError):
                remote.launch_settings('ista64',engine)
            router.parent.mkdir(parents=True)
            router.touch()
            engine.digest.return_value = 'changed'
            with self.assertRaises(remote.SwitchError):
                remote.launch_settings('ista64',engine)
            engine.digest.return_value = remote.REPAIR_SHA
            for profile, size, batch in [('ista32',32768,512),('ista64',65536,256)]:
                ctx,options,b,libs = remote.launch_settings(profile,engine)
                self.assertEqual((ctx,b,libs[-1]),(size,batch,remote.REPAIR_ROUTER))
                cmd,_ = remote.ista_command(self.root,ctx,options,batch=b,libraries=libs)
                self.assertEqual(cmd[cmd.index('--ctx-checkpoints')+1],'2')
                for flag in ('-ctk','-ctv'):
                    if size==65536:
                        self.assertEqual(cmd[cmd.index(flag)+1],'q8_0')
                    else:
                        self.assertNotIn(flag,cmd)
                model = remote.Ista(Mock(),None,None,ctx,libs)
                self.assertTrue(model.can_reuse and model.can_repair and model.can_pair)

    def test_verified_optional_long_router(self):
        router = self.root/remote.LONG_ROUTER
        engine = Mock()
        with patch.object(remote, 'ROOT', self.root):
            ctx, options, batch, libs = remote.launch_settings('ista32',engine)
            self.assertEqual((ctx,options), remote.ISTA_PROFILES['ista32'])
            self.assertEqual((batch,libs), (128,remote.LIBS))
            router.parent.mkdir(parents=True)
            router.touch()
            engine.digest.return_value = 'changed'
            with self.assertRaises(remote.SwitchError):
                remote.launch_settings('ista32',engine)
            self.assertEqual(remote.launch_settings('ista',engine)[2:],(128,remote.LIBS))
            engine.digest.return_value = remote.LONG_SHA
            ctx,options,batch,libs = remote.launch_settings('ista32',engine)
            self.assertEqual((ctx,batch,libs[-1]), (32768,512,remote.LONG_ROUTER))
            cmd,env = remote.ista_command(self.root,ctx,options,batch=batch,libraries=libs)
            for key,value in [('-b','512'),('-ub','512'),('--ctx-checkpoints','2'),('--cache-ram','0')]:
                self.assertEqual(cmd.count(key),1)
                self.assertEqual(cmd[cmd.index(key)+1],value)
            self.assertNotIn('router/r6',env['LD_LIBRARY_PATH'])
            self.assertIn(str(router.parent),env['LD_LIBRARY_PATH'])
            router.unlink()
            router.symlink_to(self.root/'missing')
            with self.assertRaises(remote.SwitchError):
                remote.launch_settings('ista32',engine)

    def test_repair_router_requires_own_pin(self):
        engine = Mock()
        with patch.object(remote, 'ROOT', self.root):
            for name in (remote.LONG_ROUTER,remote.REPAIR_ROUTER):
                router = self.root/name
                router.parent.mkdir(parents=True)
                router.touch()
            engine.digest.return_value = remote.LONG_SHA
            with self.assertRaises(remote.SwitchError):
                remote.launch_settings('ista32',engine)
            engine.digest.return_value = remote.REPAIR_SHA
            ctx,opts,batch,libs = remote.launch_settings('ista32',engine)
            self.assertEqual((ctx,opts[-1],batch,libs[-1]),(32768,'2',512,remote.REPAIR_ROUTER))
            self.assertEqual(remote.launch_settings('ista',engine)[3],remote.LIBS)
            model = remote.Ista(None,None,terminal,ctx,libs)
            self.assertTrue(model.can_reuse and model.can_repair)

    def test_repair_sampling_guard(self):
        from jetson.ista133.grade import cases as historical
        from quality.ista134 import cases as fresh
        from quality.ista131.bundle import tasks
        from quality.ista134 import tasks as fresh_tasks
        from quality.ista108.client import request
        calls = []
        count = 2048
        @contextmanager
        def http(path, body):
            if path.endswith('tokens'):
                yield BytesIO(json.dumps(dict(input_tokens=count)).encode())
            else:
                calls.append(body)
                yield BytesIO()
        def submit(text, *, mode='short', scope='chat', repair='standalone', history=(), lib=remote.REPAIR_ROUTER):
            model = remote.Ista(None,None,terminal,32768,(*remote.LIBS[:-1],lib))
            model.http = http
            body = terminal.request_body(history,text,False,mode)
            list(model.transport(None,'',body,scope=scope,repair=repair))
            return calls[-1]
        bank = historical() | fresh()
        for job in tasks()+fresh_tasks():
            prompt, selected = ista_harness.ista_turn(bank[job['name']].prompt)
            self.assertTrue(selected)
            for policy in ('standalone','auto'):
                self.assertEqual(submit(prompt,repair=policy),dict(request(job),presence_penalty=0.0))
        self.assertFalse(ista_harness.ista_turn('Explain the color blue.')[1])
        for extra in [dict(scope='project'),dict(mode='off'),
                      dict(history=[dict(role='assistant',content='old')]),dict(lib=remote.LONG_ROUTER)]:
            with self.assertRaises(remote.SwitchError):
                submit(prompt,**extra)
            self.assertEqual(submit(prompt,repair='auto',**extra)['presence_penalty'],1.5)
        for count in (2049,31744):
            with self.assertRaises(remote.SwitchError):
                submit(prompt)
            self.assertEqual(submit(prompt,repair='auto')['presence_penalty'],1.5)

    def test_auto_signature_chat_only(self):
        prompt = 'Implement a Python function. def sum_items(xs): return 0'
        self.app.turn('/model ista32')
        self.app.project = None
        self.app.turn(prompt)
        self.assertEqual(self.link.request.call_args.args,
                         ('chat',[ista_harness.ista_message(prompt),False,'short',prompt,'signature']))
        self.app.turn('/plain '+prompt)
        self.assertEqual(len(self.link.request.call_args.args[1]),4)

    def test_repair_does_not_read_files_or_enter_history(self):
        from quality.ista134 import cases
        question = next(iter(cases().values())).prompt
        with self.assertRaises(ValueError):
            self.app.turn('/repair '+question)
        self.app.turn('/model ista32')
        with patch.object(self.app.project,'turn') as project:
            self.app.turn('/repair '+question)
            project.assert_not_called()
        frame = self.link.request.call_args.args
        self.assertEqual(frame, ('repair',[ista_harness.ista_message(question), 'short']))
        with self.assertRaises(ValueError):
            self.app.turn('/repair Explain the color blue.')
        active = Mock(context=32768, can_reuse=True, can_repair=True)
        active.child.poll.return_value = None
        def answer(history,text,mode,*,repair=False):
            self.assertEqual(mode,'short')
            if repair:
                self.assertFalse(history)
                self.assertEqual(text,frame[1][0])
            elif text == 'next':
                self.assertEqual([r['content'] for r in history],['first','ok'])
            history.extend([dict(content=text),dict(content='ok')])
        active.answer.side_effect = answer
        @contextmanager
        def session(*args):
            yield lambda profile: active
        events = [('model','ista32'),('chat',['first',False,'short']),frame,('chat',['next',False,'short'])]
        with patch.object(desktop_peer,'ista_session',session), patch.object(desktop_peer,'send'):
            desktop_peer.run(events,Mock(),terminal,Mock(),Mock())
        self.assertEqual(active.answer.call_count,3)
        self.assertEqual(active.answer.call_args_list[1].kwargs,dict(repair='standalone'))

    def test_prefix_capability_in_model_handshake(self):
        frames = [['ready', True], ['selected','ista32'], ['prefix',True], ['done',None],
                  ['selected','qwen4'], ['prefix',False], ['done',None]]
        link = desktop.Link(BytesIO(),BytesIO(b''.join(json.dumps(f).encode()+b'\n' for f in frames)))
        self.assertFalse(link.prefix)
        self.assertEqual(link.request('model','ista32'),'ista32')
        self.assertTrue(link.prefix)
        self.assertEqual(link.request('model','qwen4'),'qwen4')
        self.assertFalse(link.prefix)

    def test_clear_discards_prefix(self):
        active = Mock(context=32768, last_scope='project', can_reuse=True)
        active.child.poll.return_value = None
        @contextmanager
        def session(*args):
            yield lambda profile: active
        with patch.object(desktop_peer,'ista_session',session), patch.object(desktop_peer,'send') as send:
            desktop_peer.run([('model','ista32'),('new',None)],Mock(),terminal,Mock(),Mock())
        send.assert_any_call('prefix',True)
        self.assertIsNone(active.last_scope)

    def test_reuse_after_complete_stream_only(self):
        model = remote.Ista(None,None,terminal,32768,(*remote.LIBS[:-1],remote.LONG_ROUTER))
        history = []
        requests = []
        size = 2049
        finish = 'stop'
        @contextmanager
        def http(path, body):
            if path.endswith('tokens'):
                yield BytesIO(json.dumps({'input_tokens':size}).encode())
            else:
                requests.append(body)
                choice = dict(delta=dict(content='value'),finish_reason=finish)
                event = json.dumps(dict(choices=[choice]))
                yield BytesIO(('data: '+event+'\n\ndata: [DONE]\n').encode())
        model.http = http
        model.answer(history,'first','short')
        size = 31745
        with self.assertRaises(remote.SwitchError):
            model.answer(history,'over','short')
        size = 31744
        model.answer(history,'next','short')
        self.assertEqual(requests[-1]['messages'],history[:-1])
        self.assertEqual(len(history),4)
        model.answer([], 'project', 'short', quiet=True)
        model.answer([], 'project again', 'short', quiet=True)
        model.answer(history, 'chat again','short')
        finish = 'length'
        with self.assertRaises(terminal.Unavailable):
            model.answer(history, 'incomplete','short')
        finish = 'stop'
        model.answer(history, 'after cutoff','short')
        size = 2048
        model.answer(history, 'small','off')
        size = 2049
        model.answer(history, 'after short','off')
        self.assertEqual([body['cache_prompt'] for body in requests],
                         [False,True,False,True,False,True,False,False,False])
        self.assertNotIn('incomplete', [m['content'] for m in history])

    def test_busy_and_failed_load(self):
        (self.root/'logs').mkdir()
        (self.root/'logs/server.pid').write_text('12')
        (self.root/'runs').mkdir()
        runtime = Mock()
        with (patch.object(remote, 'ROOT', self.root), patch.object(remote, 'check_idle') as idle,
              patch.object(remote, 'verify_files'), patch.object(remote, 'verify_weights', return_value={}),
              patch.object(remote, 'identity', return_value={}), patch.object(remote, 'service') as svc,
              patch.object(remote, 'restore_owner') as restore, patch.object(remote, 'checked', return_value=''),
              patch('ga1a_os.smoke.check'), patch('ga1a_os.engine.entries', return_value={}),
              patch.object(remote.subprocess, 'run', return_value=Mock(returncode=1)),
              patch.object(remote, 'running_ista', side_effect=OSError)):
            idle.side_effect = remote.SwitchError('Busy')
            with self.assertRaises(remote.SwitchError), remote.ista_session(runtime, terminal):
                self.fail()
            svc.assert_not_called()
            restore.assert_not_called()
            idle.side_effect = None
            with self.assertRaises(OSError), remote.ista_session(runtime, terminal) as load:
                load('ista')
            svc.assert_called_once_with('stop')
            restore.assert_called_once()

    def test_verification_binds_file_and_pin(self):
        path = self.root/'model'
        path.write_bytes(b'one')
        with patch.object(remote, 'ROOT', self.root), patch.object(remote, 'checked') as check:
            runtime = Mock(STATE=self.root)
            for _ in range(2):
                remote.verify_weights(runtime, {'model':'abc'}, self.root)
            check.assert_called_once()
            path.write_bytes(b'replacement')
            remote.verify_weights(runtime, {'model':'abc'}, self.root)
            remote.verify_weights(runtime, {'model':'xyz'}, self.root)
            self.assertEqual(check.call_count, 3)

    def test_no_dispatch_to_busy_owner_or_other_session(self):
        (self.root/'logs').mkdir()
        (self.root/'logs/server.pid').write_text('12')
        runtime = Mock()
        runtime.session.return_value = dict(owns_model=False, model_pid=12, model_port=8094,
                                            browser_port=10000, editor_port=10001)
        runtime.model_status.return_value = {'sleeping':False}
        runtime.get.return_value = [dict(n_ctx=32768, is_processing=True)]
        with (patch.object(remote, 'ROOT', self.root), patch.object(remote, 'other_terminal') as other,
              patch.object(remote, 'checked', side_effect=lambda *cmd: '12' if cmd[0]=='pgrep' else '')):
            other.return_value = True
            with self.assertRaises(remote.SwitchError):
                remote.check_idle(runtime, 12, gateway=True)
            runtime.get.assert_not_called()
            other.return_value = False
            with self.assertRaises(remote.SwitchError):
                remote.check_idle(runtime, 12, gateway=True)
            runtime.get.assert_called_once()
            runtime.get.return_value[0]['is_processing'] = False
            remote.check_idle(runtime, 12, gateway=True)

    def test_recovery_failure_ends_peer_without_false_selection(self):
        @contextmanager
        def session(*args):
            active = Mock()
            active.child.poll.return_value = None
            yield lambda profile: active
            raise remote.RecoveryError('Unconfirmed')
        with patch.object(desktop_peer, 'ista_session', session), patch.object(desktop_peer, 'send') as send:
            desktop_peer.run([('model','ista'),('model','qwen4'),('chat',['Hi',False,'off'])],
                             Mock(),terminal,Mock(),Mock())
        send.assert_any_call('fatal', 'Unconfirmed')
        self.assertFalse(any(call.args == ('selected','qwen4') for call in send.call_args_list))

    def test_hash_rejection_and_pins(self):
        from hashlib import sha256
        import sys
        import subprocess
        manifest = self.root/'weights.json'
        example = self.root/'example'
        example.write_bytes(b'model')
        manifest.write_text(json.dumps({'example':sha256(b'model').hexdigest()}))
        cmd = [sys.executable, '-IB', '-c', remote.VERIFY, str(manifest)]
        subprocess.run(cmd, cwd=self.root, check=True)
        example.write_bytes(b'changed')
        self.assertNotEqual(subprocess.run(cmd, cwd=self.root).returncode, 0)
        root = Path(__file__).resolve().parents[1]
        files = root/'results/2026-12-18/lab-130/ista130/pairs'
        self.assertIn(remote.PINS[remote.CUDA]+'  candidate.so', (files/'cuda.txt').read_text())
        self.assertIn(remote.PINS[remote.ENGINE]+'  libllama.so.1', (files/'qualification.txt').read_text())
        self.assertEqual(remote.PINS[remote.MONITOR],sha256((root/'jetson'/remote.MONITOR).read_bytes()).hexdigest())

    def test_server_belongs_to_resource_monitor(self):
        monitor = Mock(pid=123)
        model = remote.Ista(monitor, 'unused', Mock())
        @contextmanager
        def http(path):
            yield BytesIO(b'{"status":"ok"}' if path=='/health' else b'[{"n_ctx":8192,"is_processing":false}]')
        model.http = http
        model.answer = lambda history, *a, **kw: history.append({'content':'7'})
        parent = 123
        def read(path):
            if str(path)=='/proc/456/status':
                return f'Name: llama-server\nPPid:\t{parent}\n'
            self.assertEqual(str(path), '/proc/456/maps')
            return ''.join(str((self.root/name).resolve())+'\n'
                           for name in (*remote.LIBS, *remote.WEIGHTS, remote.DRAFT))
        with (patch.object(remote, 'ROOT', self.root), patch.object(remote, 'checked', return_value='456'),
              patch.object(Path, 'read_text', read)):
            model.ready()
            parent = 789
            with self.assertRaisesRegex(remote.SwitchError, 'process'):
                model.ready()

    def test_loading_only_retries_health(self):
        from unittest.mock import MagicMock
        child = Mock()
        child.poll.return_value = None
        model = remote.Ista(child, 'unused', terminal)
        conn = MagicMock()
        conn.getresponse.return_value.__enter__.return_value.status = 503
        with patch.object(remote, 'HTTPConnection', return_value=conn):
            with self.assertRaisesRegex(OSError, 'loading'), model.http('/health'):
                self.fail()
            with self.assertRaisesRegex(remote.SwitchError, '503'), model.http('/slots'):
                self.fail()
