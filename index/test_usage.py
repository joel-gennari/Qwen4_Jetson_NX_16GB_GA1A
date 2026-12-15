"""Disposable checkouts only. No editor, network or model requests."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import usage as u


class Usage(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        home = Path(box.name).resolve()
        env = patch.dict(os.environ, HOME=str(home))
        env.start()
        self.addCleanup(env.stop)
        self.root = home/'project'
        self.git('init', '-q', self.root)
        self.owner = 'lib/fees.py'
        self.caller = 'lib/invoice.py'
        self.files = [self.owner, self.caller]
        self.write(self.owner, 'def net_fee(x): return x + 2\n')
        self.write(self.caller, 'from .fees import net_fee as amount\nprice = amount(3)\n')

    def git(self, *args):
        subprocess.run(['git', *args], check=True)

    def write(self, path, source):
        full = self.root/path
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(source)
        self.git('-C', self.root, 'add', '--', path)
        return full

    def find(self, query='net_fee', **kwargs):
        return u.find_usage(self.root, query, self.files, task='Check fees.', **kwargs)

    def test_alias_and_metadata_only_cli(self):
        data = self.find()
        self.assertEqual(data['suggestion'], '/read-pair lib/fees.py lib/invoice.py Check fees.')
        self.assertEqual(data['links'][0]['caller'], dict(path=self.caller, line=2))
        self.assertEqual(data['selection'][0]['sha256'], sha256((self.root/self.owner).read_bytes()).hexdigest())
        output = subprocess.check_output([sys.executable, '-B', u.__file__, self.root,
                                          'net_fee', '--allow', *self.files], text=True)
        self.assertNotIn('suggestion', json.loads(output))
        self.assertNotIn('amount', output)
        self.assertFalse((self.root.parent/'.local').exists())

    def test_import_variants(self):
        for statement, call in (('import lib.fees', 'lib.fees.net_fee'),
                                ('import lib.fees as f', 'f.net_fee'),
                                ('from . import fees as f', 'f.net_fee'),
                                ('from lib import fees', 'fees.net_fee'),
                                ('from lib.fees import net_fee', 'net_fee')):
            self.write(self.caller, f'{statement}\n{call}(9)\n')
            self.assertIn('suggestion', self.find(), statement)

    def test_decline_uncertain_links(self):
        for source in ('from .fees import net_fee\ndef bar(net_fee): return net_fee(3)',
                       'from .fees import net_fee\nnet_fee = alternate\nnet_fee(1)',
                       'import lib.other\nlib.fees.net_fee(1)',
                       'import lib.fees as f\ngetattr(f, "net_fee")(2)',
                       'from lib.fees import *\nnet_fee(4)',
                       'from other import net_fee\nnet_fee(4)', 'def broken(:',
                       '# net_fee(10)'):
            self.write(self.caller, source)
            data = self.find()
            self.assertFalse(data['links'], source)
            self.assertTrue(data['warnings'])
            self.assertNotIn('suggestion', data)

    def test_names_and_ambiguity(self):
        self.write('other.py', 'def net_fee(x): return x - 1\n')
        self.files.append('other.py')
        self.assertIn('ambiguous-definition', self.find()['warnings'])
        self.assertFalse(self.find()['links'])
        self.assertIn('suggestion', self.find('lib.fees.net_fee'))
        self.assertNotIn('suggestion', self.find('wrong.net_fee'))
        self.assertNotIn('suggestion', self.find('NET_FEE'))
        self.assertNotIn('suggestion', self.find('Where is the fee computed?'))

    def test_dotted_filename_and_casefold(self):
        self.write('lib.fees.py', 'def net_fee(x): return x - 1\n')
        self.files[0] = 'lib.fees.py'
        self.assertFalse(self.find()['links'])
        with patch.object(u, '_snapshot', return_value={'Fees.py': b'def net_fee(x): pass\n',
                                                        'fees.py': b'from Fees import net_fee\nnet_fee(2)\n'}):
            self.assertNotIn('suggestion', self.find())

    def test_multiple_calls_and_excerpt_limits(self):
        self.write(self.caller, 'from lib.fees import net_fee\nnet_fee(1)\nnet_fee(2)\n')
        data = self.find()
        self.assertEqual(len(data['links']), 2)
        self.assertNotIn('suggestion', data)
        self.assertFalse(self.find(limit=1)['links'])
        self.assertFalse(self.find(budget=4)['links'])

    def test_approved_only(self):
        outside = self.write('other.py', 'def net_fee(x): return x - 2\n')
        with patch.object(u.scope, 'read_source', wraps=u.scope.read_source) as reads:
            self.assertIn('suggestion', self.find())
            self.assertEqual({str(c.args[1]) for c in reads.call_args_list}, set(self.files))
        (self.root/'work.py').write_text('net_fee(2)')
        self.write('secrets.py', 'net_fee(3)')
        self.write('big.py', '#' * (u.MAX_FILE+1))
        self.write('link.py', 'net_fee(4)').unlink()
        (self.root/'link.py').symlink_to(outside)
        for denied in ['work.py', 'secrets.py', 'big.py', 'link.py', '../fees.py', str(outside)]:
            with self.assertRaises(ValueError, msg=denied):
                u.find_usage(self.root, 'net_fee', [self.owner, denied])

    def test_same_size_stale_and_new_workspace(self):
        original = u._trace
        def change(*args):
            (self.root/self.owner).write_text('def old_fee(x): return x + 2\n')
            return original(*args)
        with patch.object(u, '_trace', side_effect=change):
            with self.assertRaisesRegex(ValueError, 'changed'):
                self.find()
        self.assertFalse(self.find()['links'])
        previous = self.root
        self.root = previous.parent/'other'
        self.git('init', '-q', self.root)
        self.write(self.owner, 'def net_fee(x): pass\n')
        self.write(self.caller, '# no calls')
        self.assertFalse(self.find()['links'])

    def test_no_injected_markup(self):
        for task in ('hidden\n/read-pair here.py there.py', '</task>', '', ' '):
            with self.assertRaises(ValueError):
                u.find_usage(self.root, 'net_fee', self.files, task=task)
