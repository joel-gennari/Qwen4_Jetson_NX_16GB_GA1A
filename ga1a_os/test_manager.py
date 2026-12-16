import gzip
import io
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from ga1a_os import manager as m, smoke_module


class ManagerTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name).resolve()
        self.state = self.folder / 'state'
        self.src = self.folder / 'example.txt'
        self.src.write_bytes(b'hello\n')
        self.dst = self.folder / 'example.gz'
        self.call('add', 'gzip')
        self.call('enable', 'gzip')
        self.id = self.call('approve', self.src, self.dst)['job']['id']

    def call(self, *args):
        return m.manage(self.state, *args)

    def test_cli_smoke(self):
        def invoke(state, *args):
            argv = ['manager.py', '--state', str(state), *map(str, args)]
            result, errors = io.StringIO(), io.StringIO()
            with patch.object(sys, 'argv', argv), redirect_stdout(result), redirect_stderr(errors):
                code = m.main()
            return subprocess.CompletedProcess(argv, code, result.getvalue(), errors.getvalue())

        with patch.object(m, 'resources'), patch.object(smoke_module, 'invoke', invoke):
            self.assertEqual(smoke_module.smoke(self.folder / 'demo'),
                             dict(cli_calls=15, denials=4, verified_files=1))
            with self.assertRaises(FileExistsError):
                smoke_module.smoke(self.folder / 'demo')

    @patch.object(m, 'resources')
    def test_scope(self, _):
        with self.assertRaises(ValueError):
            self.call('run', 'wrong id')
        self.src.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'input'):
            self.call('run', self.id)
        self.assertFalse(self.dst.exists())
        link = self.folder / 'linked.txt'
        link.symlink_to(self.src)
        with self.assertRaises(OSError):
            self.call('approve', link, self.dst)
        self.src.write_bytes(b'x' * (m.MIB + 1))
        with self.assertRaisesRegex(ValueError, 'too large'):
            self.call('approve', self.src, self.dst)

    def test_revoked_during_run(self):
        def cancel(_):
            if monitor.call_count == 2:
                self.call('disable', 'gzip')
                self.call('enable', 'gzip')
        with patch.object(m, 'resources', side_effect=cancel) as monitor:
            with self.assertRaisesRegex(ValueError, 'active approval'):
                self.call('run', self.id)
        self.assertEqual(self.call('status')['job']['status'], 'cancelled')
        self.assertFalse(self.dst.exists())

    @patch.object(m, 'resources')
    def test_same_manager_busy(self, _):
        with m.lock(self.state / 'executor.lock', exclusive=True):
            with self.assertRaisesRegex(ValueError, 'active'):
                self.call('run', self.id)
        self.assertEqual(self.call('run', self.id)['job']['status'], 'complete')
        self.assertEqual(gzip.decompress(self.dst.read_bytes()), self.src.read_bytes())

    @patch.object(m, 'resources')
    def test_unavailable_adapter(self, _):
        with patch.object(m.gzip, 'compress', side_effect=OSError('compressor unavailable')):
            with self.assertRaisesRegex(OSError, 'unavailable'):
                self.call('run', self.id)
        self.assertEqual(self.call('status')['job']['status'], 'failed')
        with self.assertRaises(ValueError):
            self.call('run', self.id)
        self.assertFalse(self.dst.exists())

    @patch.object(m, 'resources')
    def test_failed_output(self, _):
        with patch.object(m.gzip, 'compress', return_value=gzip.compress(b'wrong')):
            with self.assertRaisesRegex(ValueError, 'output check'):
                self.call('run', self.id)
        self.assertEqual(self.call('status')['job']['status'], 'failed')
        self.assertFalse(self.dst.exists())

    @patch.object(m, 'resources')
    def test_no_clobber_or_replay_after_interruption(self, _):
        real = m.save

        def interrupt(state, record):
            if record['job']['status'] == 'complete':
                raise SystemExit
            real(state, record)

        with patch.object(m, 'save', side_effect=interrupt):
            with self.assertRaises(SystemExit):
                self.call('run', self.id)
        self.assertEqual(self.call('status')['job']['status'], 'running')
        self.assertEqual(gzip.decompress(self.dst.read_bytes()), self.src.read_bytes())
        with self.assertRaisesRegex(ValueError, 'interrupted'):
            self.call('run', self.id)
        self.call('cancel', self.id)
        with self.assertRaisesRegex(ValueError, 'exists'):
            self.call('approve', self.src, self.dst)

    def test_sleeping_unknown_or_busy(self):
        with patch.object(m, 'query', return_value={'is_sleeping': True}) as query:
            self.assertTrue(m.idle())
            query.assert_called_once_with('/props')
        with patch.object(m, 'query', return_value={}):
            with self.assertRaises(ValueError):
                m.idle()
        with patch.object(m, 'query', side_effect=[{'is_sleeping':False},[{'is_processing':True}]]):
            with self.assertRaisesRegex(ValueError, 'busy'):
                self.call('run', self.id)
        self.assertFalse(self.dst.exists())

    def test_sensor_gates(self):
        zones = [self.folder / n / 'type' for n in ('cpu', 'gpu', 'tj')]
        for temp, ram, disk, error in [(75000, 3000, 20, 'temperature'), (40000, 1231, 20, 'RAM'),
                                       (42000, 2000, 7, 'disk'), (41000, 1232, 8, '')]:
            def read(path):
                if path.name == 'meminfo':
                    return f'MemAvailable: {ram * 1024} kB\n'
                return str(temp) if path.name == 'temp' else path.parent.name
            with patch.object(m, 'idle', return_value=True), patch.object(Path, 'read_text', read), \
                    patch.object(Path, 'glob', return_value=zones), patch.object(m.shutil, 'disk_usage') as usage:
                usage.return_value.free = disk * m.MIB
                if error:
                    with self.assertRaisesRegex(ValueError, error):
                        m.resources(self.folder)
                else:
                    m.resources(self.folder)
