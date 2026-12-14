"""Offline lifecycle checks only. Never access an inference server or signal real jobs."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

from jetson.snapshot52 import prepare
from jetson.tune import monitor

# Test the same flat import layout used by the staged scripts.
with patch.dict(sys.modules, monitor=monitor):
    from jetson.snapshot52 import manager
    with patch.dict(sys.modules, manager=manager):
        from jetson.snapshot52 import worker


class Trial(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.bundle = self.root/'bundle'
        self.bundle.mkdir()
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        Path('logs').mkdir()
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(manager, 'BUNDLE', self.bundle))
        self.stack.enter_context(patch.object(worker, 'BUNDLE', self.bundle))
        self.stack.enter_context(patch.object(manager, 'cancelled', False))

    def stub(self, name, **kwargs):
        return self.stack.enter_context(patch.object(manager, name, **kwargs))

    def simulated(self, running=True):
        self.stub('preflight')
        self.stub('check_profile')
        self.stub('prior_state', return_value=3456 if running else None)
        return (self.stub('stop_idle'), self.stub('wait_stopped'), self.stub('guarded'),
                self.stub('restore'))

    def test_guard_failure_and_cleanup(self):
        stop, wait, guarded, restore = self.simulated()
        original = self.bundle/'other.bin'
        original.write_text('unrelated')

        def fail(options):
            self.assertEqual(options, ['--smoke'])
            folder = self.bundle/'slots'
            self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
            (folder/'stale.bin').write_text('fixture')
            raise RuntimeError('mock guard limit')

        guarded.side_effect = fail
        with self.assertRaisesRegex(RuntimeError, 'guard limit'):
            manager.session(['--smoke'])
        stop.assert_called_once_with(3456)
        wait.assert_called_once()
        restore.assert_called_once()
        self.assertFalse((self.bundle/'slots').exists())
        self.assertEqual(original.read_text(), 'unrelated')

    def test_originally_stopped(self):
        stop, wait, guarded, restore = self.simulated(False)
        manager.session([])
        guarded.assert_called_once_with([])
        for action in [stop, wait, restore]:
            action.assert_not_called()
        self.assertFalse((self.bundle/'slots').exists())
        self.assertEqual((self.bundle/'state.before').read_text(), 'stopped')

    def test_running_restored(self):
        stop, wait, guarded, restore = self.simulated()
        manager.session([])
        for action in [stop, wait, guarded, restore]:
            action.assert_called_once()
        self.assertEqual((self.bundle/'state.before').read_text(), 'running')

    def test_prior_scratch_untouched(self):
        stop, _, guarded, restore = self.simulated()
        (self.bundle/'slots').mkdir()
        with self.assertRaises(FileExistsError):
            manager.session([])
        self.assertTrue((self.bundle/'slots').is_dir())
        for action in [stop, guarded, restore]:
            action.assert_not_called()

    def test_busy_before_stop(self):
        stop, _, guarded, restore = self.simulated()
        manager.prior_state.side_effect = RuntimeError('busy')
        with self.assertRaisesRegex(RuntimeError, 'busy'):
            manager.session([])
        for action in [stop, guarded, restore]:
            action.assert_not_called()

    def test_race_on_second_idle_check(self):
        # Mock both pidfd operations, including platforms without pidfd support.
        self.stub('prior_state', return_value=999)
        with patch.object(os, 'pidfd_open', create=True, return_value=123), \
                patch.object(os, 'close') as close, \
                patch.object(signal, 'pidfd_send_signal', create=True) as send:
            with self.assertRaisesRegex(RuntimeError, 'changed'):
                manager.stop_idle(444)
            send.assert_not_called()
            close.assert_called_once_with(123)

    def test_shutdown_error_still_restores(self):
        _, wait, guarded, restore = self.simulated()
        wait.side_effect = RuntimeError('shutdown')
        with self.assertRaisesRegex(RuntimeError, 'shutdown'):
            manager.session([])
        guarded.assert_not_called()
        restore.assert_called_once()

    def test_cancelled_and_restore_errors(self):
        _, _, guarded, restore = self.simulated()
        manager.cancel()
        with self.assertRaisesRegex(RuntimeError, 'Cancelled'):
            manager.session([])
        guarded.assert_not_called()
        restore.assert_not_called()
        manager.cancelled = False
        restore.side_effect = RuntimeError('failed restoration')
        with self.assertRaisesRegex(RuntimeError, 'failed restoration'):
            manager.session([])
        self.assertFalse((self.bundle/'slots').exists())

    def test_restoration_drops_lock(self):
        self.stub('check_profile')
        self.stub('prior_state', return_value=345)
        with patch.object(subprocess, 'run') as run, \
                patch.object(manager.HTTP, 'open', return_value=io.BytesIO(b'{"status":"ok"}')):
            manager.restore()
        self.assertEqual(run.call_args.args[0], ['./qwen4', 'start'])
        self.assertTrue(run.call_args.kwargs['close_fds'])

    def test_slot_checks(self):
        for data in [b'[{"is_processing":true,"n_ctx":32768}]',
                     b'[{"is_processing":false,"n_ctx":8192}]']:
            with patch.object(manager.HTTP, 'open', return_value=io.BytesIO(data)):
                with self.assertRaisesRegex(RuntimeError, 'slot'):
                    manager.slots(8094)

    def test_worker_uses_current_boost(self):
        args, env = worker.launch()
        self.assertEqual(args[:5], ['./serve', 'IQ1_M', '0', '32768', '18094'])
        for flag, value in [('-b', '1024'), ('-ub', '1024'), ('--spec-draft-n-max', '4'),
                            ('--spec-type', 'ngram-simple,draft-dflash2')]:
            self.assertEqual(args[args.index(flag)+1], value)
        self.assertIn('dot-experiment/group15/full', env['LD_LIBRARY_PATH'])
        self.assertIn('tune/compact', env['LD_LIBRARY_PATH'])
        self.assertIn('router/r6', env['LD_LIBRARY_PATH'])
        self.assertEqual(env['QWEN4_BUILD'], 'shortlist')

    def test_worker_reaps_failed_child(self):
        child = Mock()
        child.poll.return_value = None
        child.wait.side_effect = [subprocess.TimeoutExpired('fixture', 5), 0]
        worker.stop(child)
        child.terminate.assert_called_once()
        child.kill.assert_called_once()
        self.assertEqual(child.wait.call_count, 2)

    def test_guarded_launch(self):
        server = Mock(pid=3737)
        server.poll.return_value = 0

        def help_output(args, **kwargs):
            self.assertEqual(args[-1], '--help')
            print('--slot-save-path', file=kwargs['stdout'])

        parent = b'python3\0-B\0tune/monitor.py\0'+os.fsencode(self.bundle/'guard.csv')+b'\0'
        with patch.object(Path, 'read_bytes', return_value=parent), \
                patch.object(signal, 'signal'), patch.object(subprocess, 'run', side_effect=help_output), \
                patch.object(subprocess, 'Popen', return_value=server) as p, \
                patch.object(worker, 'ready') as ready, patch.object(worker, 'trial') as trial, \
                patch.object(sys, 'argv', ['worker.py', '--smoke']):
            worker.main()
        self.assertEqual(p.call_args.args[0][-2:], ['--slot-save-path', str(self.bundle/'slots')+'/'])
        ready.assert_called_once_with(server)
        trial.assert_called_once_with(server, ['--smoke'])

    def test_worker_rejects_unguarded_launch(self):
        with patch.object(Path, 'read_bytes', return_value=b'other\0'), \
                patch.object(subprocess, 'run') as runner, patch.object(subprocess, 'Popen') as launcher:
            with self.assertRaisesRegex(RuntimeError, 'monitored launcher'):
                worker.main()
        runner.assert_not_called()
        launcher.assert_not_called()

    def test_staging(self):
        out = self.root/'prepared'
        prepare.prepare(out)
        self.assertEqual(out.stat().st_mode & 0o777, 0o700)
        for row in (out/'inputs.sha256').read_text().splitlines():
            digest, name = row.split('  ')
            self.assertEqual(hashlib.sha256((out/name).read_bytes()).hexdigest(), digest)
        for row in (out/'runtime.sha256').read_text().splitlines():
            digest, name = row.split('  ')
            if 'llama-server' not in name:
                self.assertEqual(hashlib.sha256((prepare.HERE.parent/name).read_bytes()).hexdigest(),
                                 digest)
        self.assertNotIn('slots', [x.name for x in out.iterdir()])
        with self.assertRaises(FileExistsError):
            prepare.prepare(out)
