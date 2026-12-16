"""Local contract and host boundary checks with synthetic, handwritten input."""
import hashlib
from pathlib import Path
import unittest
from unittest.mock import patch

from ga1a_worker import jobs
from quality.freight80 import task, verify


class Trial(unittest.TestCase):
    def test_frozen(self):
        for manifest in ('frozen.sha256','followup.sha256','faults.sha256'):
            for line in Path(__file__).with_name(manifest).read_text().splitlines():
                sha, filename=line.split()
                self.assertEqual(hashlib.sha256(Path(filename).read_bytes()).hexdigest(),sha)

    def test_scope(self):
        spec=task.plan()
        self.assertEqual(len(jobs.validate(spec)),6)
        self.assertEqual(spec['max_attempts'],24)
        self.assertEqual([s['verify'] for s in spec['steps']], [s['id'] for s in spec['steps']])
        for s in spec['steps']:
            self.assertEqual(s['reads'],'dependencies')
            self.assertTrue(s['source_only'])
        with patch('subprocess.Popen') as launch:
            with self.assertRaises(ValueError):
                verify.verify('levels', {'levels.js':'','extra.js':''})
            with self.assertRaises(ValueError):
                verify.verify('app', {'app.js':''})
            self.assertEqual(verify.verify('levels', {'levels.js':' '*65537})[0]['rule'],'size')
            launch.assert_not_called()

    def test_probe_refuses_unavailable(self):
        with patch('subprocess.Popen') as launch:
            process=launch.return_value.__enter__.return_value
            process.communicate.return_value=('[]','')
            process.returncode=2
            with self.assertRaises(RuntimeError):
                verify.verify('page', {'index.html':''})
            self.assertEqual(launch.call_args.args[0][1].name,'browser.cjs')
            self.assertFalse(launch.call_args.kwargs.get('shell'))

    def test_reconstruct_historical_checks(self):
        root=Path(__file__).parent
        first=(root/'original.sha256').read_text().splitlines()
        second=(root/'live.sha256').read_text().splitlines()
        insertion=''.join(line[1:] for line in (root/'resize.diff').read_text().splitlines(True)
                          if line.startswith('+'))
        current=(root/'browser.cjs').read_text()
        self.assertEqual(current.count(insertion),1)
        previous=current.replace(insertion,'')
        changes=(root/'feedback.diff').read_text().splitlines(True)
        removed=''.join(s[1:] for s in changes if s.startswith('-'))
        added=''.join(s[1:] for s in changes if s.startswith('+'))
        checks=(root/'checks.cjs').read_text()
        self.assertEqual(checks.count(added),1)
        old_checks=checks.replace(added,removed).encode()
        fourth=(root/'fourth.sha256').read_text().splitlines()
        self.assertEqual(len(second),len(fourth))
        for line in fourth:
            digest,name=line.split()
            data=old_checks if name.endswith('checks.cjs') else Path(name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(),digest)
        for line in second:
            digest,name=line.split()
            data=previous.encode() if name.endswith('browser.cjs') else Path(name).read_bytes()
            if name.endswith('checks.cjs'):
                data=old_checks
            self.assertIn(digest,[hashlib.sha256(data+x).hexdigest() for x in (b'',b'\n')])
        self.assertEqual(len(first),len(second))
        self.assertEqual([b.split()[1] for a,b in zip(first,second) if a!=b],
                         ['quality/freight80/browser.cjs'])
        removed,added=[line[1:] for line in (root/'verifier-fix.diff').read_text().splitlines()
                       if line.startswith(('+','-'))]
        self.assertEqual(previous.count(added),1)
        original=previous.replace(added,removed).encode()
        old_hash=next(s.split()[0] for s in first if s.endswith('browser.cjs'))
        self.assertEqual(hashlib.sha256(original).hexdigest(),old_hash)

    def test_whole_dependency(self):
        from quality.freight80 import strict
        for key, path, source in [('app','app.js','session.js'), ('theme','style.css','index.html')]:
            data='example '*24
            with patch.object(strict,'verify', return_value=[]) as base:
                for text in (data, data+'// another function', 'prefix\n'+data):
                    result=strict.distinct(key,{source:data,path:text})
                    self.assertEqual(result[0]['rule'],'copied_dependency')
                base.assert_not_called()
                self.assertEqual(strict.distinct(key,{source:data,path:data[:50]}),[])
                base.assert_called_once()

    def test_untimed_reply_is_counted_only_with_evidence(self):
        from quality.freight80.report import dispatches
        first=dict(attempts=1, failed={'theme':['invalid_reply']})
        second=dict(attempts=2, failed={})
        usage=[dict(attempt=2, step='theme')]
        self.assertEqual(list(dispatches([first,second],usage)),
                         [('theme',first),('theme',second)])
        with self.assertRaises(ValueError):
            list(dispatches([first,second],[]))
        with self.assertRaises(ValueError):
            list(dispatches([first,second],usage+usage))
