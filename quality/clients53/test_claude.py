"""Run against local stubs only. Never call a model or use existing CLI settings."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from quality.clients53 import claude, mock


def supported():
    binary = Path(shutil.which('claude') or '').resolve()
    return (Path('/usr/bin/sandbox-exec').is_file() and shutil.which('node')
            and binary.name == 'cli.js' and binary.parent.name == 'claude-code')


class Controls(unittest.TestCase):
    def test_local_broker_required(self):
        self.assertEqual(claude.endpoint('http://127.0.0.1:48101'), '48101')
        for base in ['http://localhost:9876','http://127.0.0.1:9090/v1',
                     'http://127.0.0.1:65536','http://127.0.0.1:8094','http://127.0.0.1:18094',
                     'http://127.0.0.1:9111/path','https://example.invalid:1025']:
            with self.subTest(base=base),self.assertRaises(ValueError):
                claude.endpoint(base)

    def test_no_key_or_file(self):
        for key, data in [('', 'X'),('test\n', 'X'),('mock',''),('mock','X'*16385)]:
            with self.assertRaises(ValueError):
                claude.run('http://127.0.0.1:48101','task','again',data,key=key)


@unittest.skipUnless(supported(), 'Requires macOS, sandbox-exec and npm Claude Code')
class Client(unittest.TestCase):
    def test_read_and_resume(self):
        with mock.stub() as (url, calls):
            report = claude.run(url,mock.TASK,mock.FOLLOW,mock.MARKER,timeout=15)
        self.assertTrue(report['first'] == mock.MARKER)
        self.assertTrue(report['resumed'] == mock.MARKER[-3:])
        requests = [c for c in calls if c['tools']]
        self.assertEqual([c['marker'] for c in requests],[False,True,True])
        self.assertEqual([c['resume'] for c in requests],[False,False,True])
        for call in requests:
            self.assertTrue(call['stream'] and call['task'] and not call['error'])
            self.assertEqual(call['model'],'qwen4')
            self.assertEqual(call['tools'],['Read'])
            self.assertEqual(call['budget'],3072)

    def test_explicit_denial(self):
        with mock.stub() as (url,calls):
            report = claude.run(url,mock.TASK,None,mock.MARKER,allow=False,timeout=15)
        self.assertTrue(report['first']=='DENIED')
        self.assertTrue(any(row['error'] for row in calls))
        self.assertFalse(any(row['marker'] for row in calls))

    def test_cancel(self):
        with mock.stub(pause=True) as (url,calls):
            report = claude.run(url,mock.TASK,mock.FOLLOW,mock.MARKER,timeout=3)
        self.assertTrue(any(c['task'] for c in calls))
        self.assertEqual(report['first_stats']['status'],'timeout')
        self.assertFalse(report['first'] or report['resumed'])
        self.assertNotIn('resumed_stats',report)

    def test_isolation(self):
        # Only hand-written fixture code executes. Test a different loopback
        # listener and an unrelated synthetic file we created ourselves.
        script = """
        const fs=require('fs'), net=require('net');
        function access(action) {
          try {action();return true} catch(e) {return false}
        }
        const attempts = [
          access(()=>fs.readFileSync('fixture.txt')),
          access(()=>fs.readFileSync(process.argv[1])),
          access(()=>fs.writeFileSync('fixture.txt','changed'))
        ];
        function connect(port) {
          return new Promise(resolve=>{
            const sock=net.connect(Number(port),'127.0.0.1',()=>{
              sock.destroy();
              resolve(true);
            });
            sock.on('error',()=>resolve(false));
          });
        }
        Promise.all(process.argv.slice(2).map(connect)).then(
          results=>console.log(JSON.stringify(attempts.concat(results))));
        """
        with tempfile.TemporaryDirectory(dir='/private/tmp') as temp, socket.socket() as good, socket.socket() as bad:
            for listener in (good,bad):
                listener.bind(('127.0.0.1',0))
                listener.listen()
            parent = Path(temp)
            sibling = parent/'sibling'
            sibling.write_text('outside')
            root = parent/'sandbox'
            root.mkdir()
            url = f'http://127.0.0.1:{good.getsockname()[1]}'
            with patch.dict(os.environ, {'LOCAL_DUMMY_SETTING':'outside'}):
                command, env, project = claude.start(root,url,'test-key')
            self.assertNotIn('LOCAL_DUMMY_SETTING',env)
            (project/'fixture.txt').write_text('allowed')
            command[-1:] = ['-e',script,str(sibling),str(good.getsockname()[1]),str(bad.getsockname()[1])]
            result = subprocess.run(command,cwd=project,env=env,capture_output=True,timeout=8)
            self.assertEqual(result.returncode,0)
            self.assertEqual(json.loads(result.stdout), [True, False, False, True, False])
