"""Disposable owner-state tests. Never call systemd or load real weights."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os import desktop, desktop_peer, ista_resident as owner, ista_session as s, terminal


class ResidentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name)
        self.start_patch(patch.object(owner.h, 'STATE', self.state))
        owner.publish(dict(profile='ista64', model_port=18094, context=65536, model_pid=1,
                           owns_model=True, owner_pid=2, editor_port=18095))

    def start_patch(self, mock):
        result = mock.start()
        self.addCleanup(mock.stop)
        return result

    def test_session_private_and_unexpected_server_rejected(self):
        self.assertEqual((self.state/'access.json').stat().st_mode & 0o777, 0o600)
        with patch.object(s, 'checked', return_value='3'), patch.object(terminal, 'request') as send:
            with self.assertRaises(s.SwitchError):
                owner.probe()
            send.assert_not_called()

    def test_slot_exclusion_and_intervening_request_invalidates_reuse(self):
        model = owner.Resident(Mock(), 'private', terminal, 32768)
        with patch.object(s.Ista, 'transport', return_value=iter(())):
            list(model.transport())
            model.last_scope = 'project'
            list(model.transport())
            self.assertEqual(model.last_scope, 'project')
            with owner.slot() as token:
                self.assertTrue(token)
                with self.assertRaises(s.SwitchError):
                    list(model.transport())
            list(model.transport())
            self.assertIsNone(model.last_scope)

    def test_two_peers_share_and_block_override(self):
        first, second = owner.Controller(), owner.Controller()
        self.addCleanup(first.close)
        self.addCleanup(second.close)
        with patch.object(owner, 'attach', return_value='warm'), patch.object(owner, 'stop_idle') as stop:
            self.assertEqual(first.select('ista64'), 'warm')
            self.assertEqual(second.select('ista64'), 'warm')
            with self.assertRaisesRegex(s.SwitchError, 'other workstations'):
                first.select('qwen4')
            stop.assert_not_called()

    def test_eof_after_override_restores_once(self):
        controller = owner.Controller()
        with patch.object(owner, 'stop_idle') as stop, patch.object(owner, 'original') as original, patch.object(
                owner, 'migrate') as restore, patch.object(desktop_peer,'send'):
            desktop_peer.run([('model','qwen4')], owner.h, terminal, Mock(), Mock(), controller)
            stop.assert_called_once()
            original.assert_called_once()
            restore.assert_called_once()

    def test_8k_load_failure_restarts_resident(self):
        with patch.object(owner, 'stop_idle'), patch.object(owner,'start') as restart, patch.object(
                s, 'ROOT', self.state), patch.object(owner, 'environment_clear', side_effect=s.SwitchError):
            (self.state/'runs').mkdir()
            with self.assertRaises(s.SwitchError), owner.temporary('ista'):
                self.fail()
            restart.assert_called_once()

    def test_busy_request_blocks_stop(self):
        with owner.slot(), patch.object(owner,'unit') as systemd:
            with self.assertRaises(s.SwitchError):
                owner.stop_idle()
            systemd.assert_not_called()

    def test_new_resident_handshake_and_fallback(self):
        frames = [('resident','ista64'),('ready',True)]
        for profile in ('ista64','ista32','ista64'):
            frames += [('selected',profile),('done',None),('done',None)]
        wire = BytesIO()
        link = desktop.Link(wire, BytesIO(b''.join(json.dumps(f).encode()+b'\n' for f in frames)))
        self.assertTrue(link.resident)
        with patch.object(terminal,'welcome'), patch.object(desktop, 'connection') as con, patch.object(
                desktop.folder_trust,'choose',return_value=(None,None,'Chat only')), patch(
                'builtins.input',side_effect=['/model ista32','/model ista64','/exit']), patch.dict(
                'os.environ',TERM='dumb'), redirect_stdout(StringIO()):
            con.return_value.__enter__.return_value = link
            desktop.main(Mock(), chat_only=True)
        self.assertEqual([v for op,v in map(json.loads,wire.getvalue().splitlines()) if op=='model'],
                         ['ista64','ista32','ista64'])

    def test_peer_generation_and_wire_handshake(self):
        frames = [('resident',True),('ready',True),('selected','ista32'),('done',None)]
        link = desktop.Link(BytesIO(), BytesIO(b''.join(json.dumps(f).encode()+b'\n' for f in frames)))
        self.assertTrue(link.live and link.resident)
        self.assertEqual(link.request('detach'),'ista32')

    def test_exit_stays_warm_and_original_explicitly_switches(self):
        for original in (False,True):
            link = Mock(live=True,resident=True,pending=None)
            link.request.side_effect = lambda op,data=None: 'ista32' if op == 'detach' else data
            with patch.object(terminal,'welcome'), patch.object(desktop,'connection') as con, patch.object(
                    desktop.folder_trust,'choose',return_value=(None,None,'Chat only')), patch(
                    'builtins.input',return_value='/exit'), patch.dict(
                    'os.environ',TERM='dumb'), redirect_stdout(StringIO()):
                con.return_value.__enter__.return_value = link
                desktop.main(Mock(), chat_only=True, original=original)
            ops = [c.args for c in link.request.call_args_list]
            expected = ([('model','qwen4'),('status','off'),('detach',)] if original else
                        [('model','ista32'),('status','quick')])
            self.assertEqual(ops,expected)

    def test_unloaded_unit_has_no_counter_but_still_starts(self):
        import subprocess
        with patch.object(owner,'unit',side_effect=[subprocess.CalledProcessError(1,'systemctl'), '']) as call, patch.object(
                owner,'attach') as attach:
            owner.start()
            self.assertEqual([c.args for c in call.call_args_list],[('reset-failed',),('start',)])
            attach.assert_called_once()

    def test_failed_start_must_not_claim_handoff(self):
        with patch.object(owner,'unit') as call, patch.object(owner,'attach',side_effect=s.SwitchError):
            with self.assertRaises(s.SwitchError):
                owner.start()
            self.assertEqual(call.call_args.args,('stop',))
