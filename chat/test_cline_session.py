"""Only synthetic Cline profiles and disposable project directories."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import cline_session as cli


class SavedTasks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        environment = patch.dict(os.environ,HOME=str(self.home))
        environment.start()
        self.addCleanup(environment.stop)
        self.project = self.home/'project'
        self.project.mkdir()
        (self.project/'.git').mkdir()
        self.storage = self.home/'.local/share/qwen4/cline'
        self.source = self.home/'temporary'
        self.fresh = self.home/'new'
        for folder,secret in [(self.source,'expired-credential'),(self.fresh,'new-credential')]:
            data = folder/'session/data'
            data.mkdir(parents=True)
            (data/'secrets.json').write_text(json.dumps(dict(openAiApiKey=secret)))
            (data/'globalState.json').write_text(json.dumps(dict(provider=folder.name)))

    def populate(self, ids):
        data = self.source/'session/data'
        (data/'state').mkdir()
        rows = [dict(id=i,cwdOnTaskInitialization=str(self.project)) for i in ids]
        (data/'state/taskHistory.json').write_text(json.dumps(rows))
        for i in ids:
            folder = data/'tasks'/i
            folder.mkdir(parents=True)
            for name in cli.TASK_FILES:
                (folder/name).write_text('["synthetic"]')
            (folder/'extra.json').write_text('["omit-me"]')

    def save(self,*ids):
        with cli.task_history(self.source,self.project,'demo') as extra:
            self.assertEqual(extra,[])
            self.populate(ids)
        path, = self.storage.glob('*/demo.json')
        return path

    def resume(self,**opts):
        return cli.task_history(self.fresh,self.project,'demo',resume=True,**opts)

    def test_temporary_default(self):
        with cli.task_history(self.source,self.project,None) as extra:
            self.populate(['100'])
            self.assertEqual(extra,[])
        self.assertFalse(self.storage.exists())

    def test_fresh_settings_and_task_update(self):
        path = self.save('123')
        self.assertEqual(path.stat().st_mode&0o777,0o600)
        self.assertEqual(path.parent.stat().st_mode&0o777,0o700)
        for secret in ('expired-credential','provider','omit-me'):
            self.assertNotIn(secret,path.read_text())
        data = self.fresh/'session/data'
        with self.resume() as extra:
            self.assertEqual(extra,['--taskId','123'])
            self.assertEqual(cli.read_json(data/'secrets.json')['openAiApiKey'],'new-credential')
            self.assertEqual(cli.read_json(data/'globalState.json')['provider'],'new')
            messages = data/'tasks/123/ui_messages.json'
            self.assertEqual(cli.read_json(messages),['synthetic'])
            messages.write_text('["new turn"]')
        self.assertIn('new turn',path.read_text())
        self.assertEqual(list(self.project.iterdir()),[self.project/'.git'])

    def test_explicit_task_selection_and_no_overwrite(self):
        path = self.save('101','102')
        before = path.read_bytes()
        with self.assertRaises(ValueError), cli.task_history(self.fresh,self.project,'demo'):
            self.fail('A name cannot silently overwrite an archive.')
        for identifier in (None,'../101','999'):
            with self.assertRaisesRegex(ValueError,'101, 102'), self.resume(selected=identifier):
                self.fail('Expected an explicit saved ID.')
        with self.assertRaises(RuntimeError), self.resume(selected='102') as extra:
            self.assertEqual(extra,['--taskId','102'])
            raise RuntimeError('Interrupted session')
        self.assertEqual(path.read_bytes(),before)

    def test_wrong_folder_and_invalid_history(self):
        path = self.save('123')
        other = self.home/'other'
        other.mkdir()
        with self.assertRaises(ValueError), cli.task_history(self.fresh,other,'demo',resume=True):
            self.fail('Distinct project.')
        for bad in [dict(project=str(other)),dict(id='../../1'),dict(cwdOnTaskInitialization=str(other))]:
            saved = cli.read_json(path)
            if 'project' in bad:
                saved.update(bad)
            else:
                saved['project'] = str(self.project)
                saved['history'][0].update(dict(id='123'),**bad)
            path.write_text(json.dumps(saved))
            with self.assertRaises(ValueError), self.resume():
                self.fail('Unsafe task data.')

    def test_names_permissions_and_links(self):
        for name in ('','..','../task','/tmp/task','.env','a'*65):
            with self.assertRaises(ValueError), cli.task_history(self.source,self.project,name):
                self.fail('Unsafe name.')
        with self.assertRaises(ValueError), cli.task_history(self.source,self.home,'demo'):
            self.fail('Storage inside the project.')
        path = self.save('123')
        path.chmod(0o644)
        with self.assertRaises(ValueError), self.resume():
            self.fail('Public permissions.')
        path.chmod(0o600)
        original = path.rename(path.with_suffix('.old'))
        path.symlink_to(original)
        with self.assertRaises(ValueError), self.resume():
            self.fail('Symlinked history.')

    def test_leaked_bridge_key_and_concurrent_writer(self):
        with self.assertRaisesRegex(ValueError,'bridge key'), cli.task_history(self.source,self.project,'demo'):
            self.populate(['123'])
            with self.assertRaisesRegex(ValueError,'Another named'), cli.task_history(self.fresh,self.project,'demo'):
                self.fail('Concurrent writer.')
            (self.source/'session/data/tasks/123/ui_messages.json').write_text('["expired-credential"]')
        self.assertFalse(list(self.storage.glob('*/*.json')))

    def test_interactive_profile_and_stale_key(self):
        data = self.fresh/'session/data'
        base = 'http://127.0.0.1:18097/ga1a/v1'
        state = dict(openAiBaseUrl=base)
        for mode in ('act','plan'):
            state[mode+'ModeApiProvider'] = 'openai'
            state[mode+'ModeOpenAiModelId'] = 'qwen4'
        (data/'globalState.json').write_text(json.dumps(state))
        with patch.object(cli.subprocess,'run') as run, patch.dict(os.environ,CLINE_YOLO='1'):
            run.return_value.stdout,run.return_value.returncode = '2.14.0',0
            _,env = cli.configure(self.fresh,base,'new-credential',interactive=True)
            self.assertNotIn('CLINE_YOLO',env)
            approvals = cli.read_json(data/'globalState.json')['autoApprovalSettings']
            self.assertFalse(approvals['enabled'] or any(approvals['actions'].values()))
            with self.assertRaises(RuntimeError):
                cli.configure(self.fresh,base,'wrong',interactive=True)

    def test_launcher_resumes_in_plan_with_the_exact_id(self):
        self.save('123','456')
        with patch.object(cli.sys,'argv',['session','--resume','demo','--task-id','456','--no-idle-review']), \
             patch.object(cli.sys.stdin,'isatty',return_value=True),patch.object(cli.sys.stdout,'isatty',return_value=True), \
             patch.object(cli.Path,'cwd',return_value=self.project),patch.object(cli.editor,'serve') as serve, \
             patch.object(cli,'configure') as configure, patch.object(cli.subprocess,'call',return_value=0) as run:
            serve.return_value.__enter__.return_value = Mock(server_port=8100,key='new-credential')
            def prepare(root, base, key, thinking, *, interactive):
                self.assertTrue(interactive)
                data = root/'session/data'
                data.mkdir(parents=True)
                (data/'secrets.json').write_text(json.dumps(dict(openAiApiKey=key)))
                return ['cline'],{}
            configure.side_effect = prepare
            self.assertEqual(cli.main(),0)
            run.assert_called_once_with(['cline','--tui','--plan','--taskId','456'],env={})


class Tunnel(unittest.TestCase):
    def test_manual_tunnel_unchanged(self):
        with patch.object(cli.subprocess, 'Popen') as launch, cli.model_tunnel(False) as port:
            self.assertEqual(port, 8094)
            launch.assert_not_called()

    def test_private_tunnel_closes_on_error(self):
        with patch.object(cli.subprocess, 'Popen') as launch, patch.object(cli.select, 'select', return_value=([1], [], [])):
            ssh = launch.return_value.__enter__.return_value
            ssh.stdout.readline.return_value = b'ready\n'
            ssh.poll.return_value = None
            with self.assertRaises(KeyboardInterrupt), cli.model_tunnel(True) as port:
                cmd = launch.call_args.args[0]
                for option in ['ExitOnForwardFailure=yes', 'StrictHostKeyChecking=yes',
                               'ControlPath=none', f'127.0.0.1:{port}:127.0.0.1:8094']:
                    self.assertIn(option, cmd)
                raise KeyboardInterrupt
            ssh.terminate.assert_called_once()

    def test_failed_tunnel_never_opens_cline(self):
        with patch.object(cli.subprocess, 'Popen') as launch, patch.object(cli.select, 'select', return_value=([], [], [])):
            ssh = launch.return_value.__enter__.return_value
            ssh.poll.return_value = None
            with self.assertRaises(RuntimeError), cli.model_tunnel(True):
                self.fail('Unexpected tunnel')
            ssh.terminate.assert_called_once()
