import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import projects
from tools.audit import findings


class LocalTests(unittest.TestCase):
    def test_private_mapping(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=str(Path(home).resolve())):
            root=Path(home)/'Test checkout'
            subprocess.run(['git','init','-q',root],check=True)
            (root/'demo.py').write_text('def available_stock(): return 2\n')
            subprocess.run(['git','-C',root,'add','demo.py'],check=True)
            projects.register('sample',root)
            self.assertEqual(projects.registry(),{'sample':str(root.resolve())})
            self.assertEqual(projects.settings().stat().st_mode & 0o777,0o600)
            result=projects.bench(root.resolve(),'available_stock')
            self.assertEqual([r['excerpts'] for r in result],[1,1])
            self.assertNotIn('demo.py',json.dumps(result))
            self.assertNotIn('available_stock',json.dumps(result))
            with self.assertRaises(ValueError): projects.register('../other',root)

    def test_local_only_patterns(self):
        for path,data in [('projects.json',b'{}'),('index.sqlite',b'x'),('test',b'\0'),
                          ('notes',b'ghp_'+b'X'*24),('record',b'/Us'+b'ers/localuser/project')]:
            self.assertTrue(list(findings(path,data)))
        self.assertFalse(list(findings('score.csv',b'decode,45.03')))

    def test_audit_checks_removed_files_and_authors(self):
        from tools import audit
        with tempfile.TemporaryDirectory() as tmp, patch.object(audit,'ROOT',Path(tmp)):
            def git(*args):
                subprocess.run(['git','-C',tmp,*args],check=True,capture_output=True)
            git('init','-q')
            git('config','user.name','Test')
            git('config','user.email','test'+'@'+'demo.test')
            git('config','commit.gpgsign','false')
            (Path(tmp)/'removed').write_text('/Us'+'ers/synthetic/example')
            git('add','removed')
            git('commit','-qm','First')
            git('rm','removed')
            git('commit','-qm','Delete fixture')
            self.assertEqual(audit.staged(),{})
            issues={k for name,raw in audit.history() for k in audit.findings(name,raw)}
            self.assertTrue({'personal path','email'}<=issues)
