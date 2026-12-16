"""Disposable engine fixtures and real loopback handlers. Never contact inference."""
from contextlib import nullcontext, redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch

from ga1a_os import engine, headless, smoke


class HeadlessTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name).resolve()
        self.state = self.base/'state'
        headless.private(self.state)

    def fixture(self):
        root = self.base/'source'
        files = {}
        for name in engine.entries():
            target = root/name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(name)
            target.chmod(0o700)
            files[name] = sha256(name.encode()).hexdigest()
        for name, dest in engine.LINKS.items():
            (root/name).symlink_to(dest)
        (root/'logs').mkdir()
        (root/'logs/private').write_text('not to be transferred')
        mock = patch.object(engine, 'entries', return_value=files)
        mock.start()
        self.addCleanup(mock.stop)
        return root

    def test_residency_is_owner_selected_and_excludes_trials(self):
        with patch.object(Path, 'home', return_value=self.base):
            self.assertEqual(headless.idle_seconds(8094), '600')
            marker = self.base/'.config/ga1a/keep-loaded'
            marker.parent.mkdir(parents=True)
            marker.touch()
            self.assertEqual(headless.idle_seconds(8094), '-1')
            self.assertEqual(headless.idle_seconds(18094), '600')
            marker.unlink()
            self.assertEqual(headless.idle_seconds(8094), '600')

    def test_optional_router_is_pinned_and_excludes_trials(self):
        root = self.fixture()
        path = root / engine.PREVIEW
        self.assertEqual(engine.libraries(root, 8094), engine.LIBRARIES)
        path.parent.mkdir()
        path.write_text('modified')
        with self.assertRaises(ValueError):
            engine.verify(root)
        with patch.object(engine, 'PREVIEW_SHA', engine.digest(path)):
            engine.verify(root)
            for port, router in [(8094, 'r88'), (18094, 'r6')]:
                _, env = headless.configuration(root, port)
                self.assertIn('router/' + router + ':', env['LD_LIBRARY_PATH'])
            staged = engine.stage(root, self.base/'new')
            self.assertEqual(engine.libraries(staged, 8094), engine.LIBRARIES)
        self.assertIn(engine.PREVIEW_SHA, (Path(__file__).parents[1]/'jetson/qwen4').read_text())

    def test_migrate_only_qualified_files(self):
        root = self.fixture()
        dest = self.base/'new'
        runtime = engine.stage(root,dest)
        engine.verify(runtime)
        self.assertFalse((runtime/'logs').exists())
        self.assertEqual((runtime/'runs').stat().st_mode & 0o777, 0o700)
        with self.assertRaises(ValueError):
            engine.stage(root,dest)
        link = runtime/next(iter(engine.LINKS))
        link.unlink()
        link.symlink_to('other')
        with self.assertRaises((OSError, ValueError)):
            engine.verify(runtime)

    def test_migration_failure_preserves_original(self):
        root = self.fixture()
        dest = self.base/'new'
        with patch('ga1a_os.engine.shutil.copyfile', side_effect=OSError('disk')):
            with self.assertRaises(OSError):
                engine.stage(root,dest)
        self.assertFalse(dest.exists())
        engine.verify(root)
        (root/'serve').write_text('changed')
        with self.assertRaises(ValueError):
            engine.stage(root,dest)
        self.assertFalse(dest.exists())

    def test_no_external_model_links(self):
        root = self.fixture()
        target = next((root/'models').iterdir())
        moved = self.base/'outside'
        target.rename(moved)
        target.symlink_to(moved)
        with self.assertRaises(ValueError):
            engine.verify(root, weights=False)

    def test_no_engine_takeover(self):
        with patch('ga1a_os.headless.subprocess.run') as check, patch('ga1a_os.headless.subprocess.Popen') as start:
            check.return_value.returncode = 0
            with self.assertRaises(ValueError):
                with headless.model(self.base,True,8094):
                    self.fail('must not enter')
            start.assert_not_called()
        with patch.object(headless, 'model_status') as verify, patch('ga1a_os.headless.subprocess.Popen') as start:
            (self.base/'logs').mkdir()
            (self.base/'logs/server.pid').write_text('123')
            with headless.model(self.base,False,8094) as pid:
                self.assertEqual(pid,123)
            start.assert_not_called()
            verify.assert_called_once()

    def test_owned_startup_failure(self):
        with patch('ga1a_os.headless.subprocess.run') as check, patch('ga1a_os.headless.subprocess.Popen') as start, \
                patch.object(headless,'get',return_value={'status':'ok'}), \
                patch.object(headless,'model_status',side_effect=ValueError('mismatch')):
            check.return_value.returncode = 1
            child = start.return_value
            child.poll.return_value = None
            with self.assertRaises(ValueError):
                with headless.model(self.base,True,18094):
                    self.fail('must not enter')
            child.terminate.assert_called_once()
            child.wait.assert_called_once()

    def test_watchdog_waits_for_wake_but_rejects_invalid_model(self):
        access = self.state/'access.json'
        access.touch()
        def ready(*args):
            access.touch()
            return nullcontext()
        with patch.object(headless, 'model', return_value=nullcontext(123)), \
                patch.object(headless, 'gateway', side_effect=ready), \
                patch.object(headless.time, 'sleep'), \
                patch.object(headless.time, 'monotonic', side_effect=[0, 15, 40, 55]), \
                patch.object(headless, 'model_status', side_effect=[{}, ValueError('mismatch')]) as check:
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                headless.serve(self.base, self.state, False, 8094)
            self.assertEqual(check.call_count, 2)
            check.assert_called_with(self.base, 123, 8094, timeout=60)

    def test_probe_timeout_is_local_to_caller(self):
        with patch.object(headless.LOCAL, 'open') as request:
            request.return_value.__enter__.side_effect = lambda: StringIO('{}')
            for path in ('health', 'props'):
                headless.get(8094, path, timeout=60)
                self.assertEqual(request.call_args.kwargs['timeout'], 60)
                headless.get(8094, path)
                self.assertEqual(request.call_args.kwargs['timeout'], 3)

    def test_gateway_loopback_and_rotation(self):
        # Run the same standalone process boundary as the packaged CLI.
        # Legacy benchmark and chat helpers each have a top-level lab module.
        subprocess.run([sys.executable, '-B', '-c',
                        'from ga1a_os.test_headless import HeadlessTests as T; '
                        't=T(); t.setUp(); t.exercise_gateway(); t.doCleanups()'],
                       check=True, timeout=15)

    def exercise_gateway(self):
        with headless.gateway(8094,self.state,123,False):
            access = headless.session(self.state)
            self.assertEqual(smoke.check(self.state)['denied'],2)
            with patch('sys.argv',['ga1a','detach','--state',str(self.state)]), redirect_stdout(StringIO()):
                headless.main()
            self.assertFalse((self.state/'access.json').exists())
        with headless.gateway(8094,self.state,123,True):
            later = headless.session(self.state)
            self.assertNotEqual(access['api_key'],later['api_key'])
            smoke.call(later['editor_port'],'/ga1a/v1/models',401,
                       headers={'Authorization':'Bearer '+access['api_key']})
        self.assertFalse((self.state/'access.json').exists())

    def test_private_state_only(self):
        self.state.chmod(0o755)
        with self.assertRaises(ValueError):
            headless.private(self.state)
        (self.base/'.git').mkdir()
        with self.assertRaises(ValueError):
            headless.private(self.base/'second')
