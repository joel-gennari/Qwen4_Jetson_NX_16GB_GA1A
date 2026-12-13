"""Scripted project reviews. Only a disposable Git root and temporary home."""
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

import server
from test_server import fixture, mock_model
import project_review as review
from review_transport import Request

SCAN = dict(concerns=['Check empty stock','Check empty stock'])
PROBE = dict(probes=[dict(id=1,rule='Never return negative stock.',quote='stock - 17',
                          case='stock=0',expected='0',predicted='-17')])
FIX = dict(findings=[dict(id=1,title='Negative reserve',suggestion='Clamp at zero.')])
DETAILS = dict(details=[dict(id=1,why='Negative inventory',check='Use 0.',limits='Check caller guards.')])


class Queue(unittest.TestCase):
    def setUp(self):
        home=tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home=Path(home.name).resolve()
        self.directory=self.home/'.local/share/qwen4/reviews'
        self.root=fixture(self.home)
        self.path=self.root/'inventory.py'
        with self.path.open('a') as out:
            print('# Never return negative stock.',file=out)
        self.files=[dict(path='inventory.py', text='do not persist this')]
        for mock in (patch.dict(os.environ,HOME=str(self.home)),patch.object(review,'QUIET',0),
                     patch.object(server,'capacity',return_value=32768),
                     patch.object(server,'post',side_effect=mock_model)):
            mock.start()
            self.addCleanup(mock.stop)
        self.chat=server.Chat(self.root)
        self.gate=self.chat.review_gate
        self.queue=self.chat.project_review
        self.addCleanup(self.queue.close)
        self.addCleanup(self.chat.idle.cancel)
        self.prompts=[]

    def status(self):
        return self.queue.command('status')

    def run_steps(self,*responses):
        for reply in responses:
            with patch.object(Request,'infer',return_value=json.dumps(reply)) as infer:
                self.queue.step()
                self.prompts.append(infer.call_args.args[0])

    def start(self):
        self.queue.command('start')
        self.queue.add(self.files)

    def finding(self):
        self.start()
        self.run_steps(SCAN,PROBE,FIX)
        item,=self.status()['findings']
        self.assertIn('inventory.py:2',item['evidence'])
        self.assertTrue(item['unread'])
        return item['id']

    def test_no_work_without_consent_or_delivery(self):
        job=dict(question='Find calculate_reserve',mode='focus')
        self.chat.action(dict(job,op='send'),lambda _:None)
        self.assertFalse(self.status()['watched'])
        self.assertFalse(self.directory.exists())
        self.queue.command('start')
        self.chat.action(dict(job,op='preview'),lambda _:None)
        self.chat.action(dict(job,op='send',mode='off'),lambda _:None)
        self.assertFalse(self.status()['watched'])
        self.chat.action(dict(job,op='send'),lambda _:None)
        self.assertEqual(self.status()['watched'],1)
        with self.assertRaises(ValueError):
            self.chat.action(dict(op='project_review',action='start',files=['invented']),print)
        with self.assertRaises(ValueError):
            server.Chat(None).action(dict(op='project_review',action='start'),print)

    def test_persistent_checkpoint_scope_and_permissions(self):
        self.start()
        self.queue.add(self.files)
        self.run_steps(SCAN,PROBE)
        self.assertEqual(len(self.status()['queue']),1)
        self.assertEqual(self.status()['queue'][0]['stage'],'verify')
        self.queue=server.Chat(self.root).project_review
        self.run_steps(FIX)
        self.assertTrue(self.status()['findings'][0]['unread'])
        self.assertFalse(server.Chat(self.home).project_review.command('status')['enabled'])
        data,=self.directory.iterdir()
        self.assertEqual(stat.S_IMODE(data.stat().st_mode),0o600)
        self.assertEqual(stat.S_IMODE(self.directory.stat().st_mode),0o700)
        self.assertNotIn('do not persist this',data.read_text())
        self.assertNotIn('def calculate_reserve',data.read_text())
        self.assertFalse(self.status()['queue'])
        self.queue.command('clear_all')
        self.assertFalse(data.exists())

    def test_restart_without_browser_and_repeat_only_after_edits(self):
        self.start()
        self.run_steps(SCAN)
        finished=threading.Event()
        def answer(prompt):
            if 'PROJECT PROBE' in prompt:
                return json.dumps(PROBE)
            self.assertIn('STAGE: VERIFY',prompt)
            finished.set()
            return json.dumps(FIX)
        with patch.object(Request,'infer',side_effect=answer) as infer, server.serve(self.root) as http:
            # No browser requests, including status polls, start this worker.
            self.assertTrue(finished.wait(3))
            worker=http.chat.project_review
            for _ in range(100):
                if not worker.running:
                    break
                threading.Event().wait(.01)
            self.assertFalse(worker.running)
            self.assertEqual(infer.call_count,2)
        self.assertFalse(worker.thread.is_alive())
        self.assertTrue(self.status()['findings'][0]['unread'])
        with patch.object(Request,'infer') as infer:
            self.queue.step()
            infer.assert_not_called()

    def test_busy_slot_and_partial_range(self):
        self.queue.command('start')
        self.queue.add([dict(path='inventory.py',first_line=2,last_line=2)])
        with patch.object(Request,'infer',side_effect=review.Stopped):
            for _ in range(4):
                self.queue.step()
        self.assertFalse(self.status()['failed'])
        self.run_steps(dict(concerns=[]))
        self.assertIn('stock - 17',self.prompts[0])
        self.assertNotIn('def calculate_reserve',self.prompts[0])
        self.assertNotIn('Never return negative',self.prompts[0])

    def test_recheck_explanation_and_read(self):
        key=self.finding()
        self.queue.command('read',key)
        self.queue.command('explain',key)
        self.run_steps(DETAILS)
        item,=self.status()['findings']
        self.assertTrue(item['unread'])
        self.assertEqual(item['details']['check'],'Use 0.')
        self.queue.command('recheck',key)
        self.queue.command('recheck_all')
        self.assertEqual(len(self.status()['queue']),1)
        self.run_steps(dict(probes=[]))
        item,=self.status()['findings']
        self.assertFalse(item['reproduced'])
        self.assertTrue(item['unread'])
        self.queue.command('clear',key)
        self.queue.add(self.files)
        self.assertFalse(self.status()['queue'])
        self.assertFalse(self.status()['findings'])

    def test_change_retires_old_evidence_and_rechecks_from_disk(self):
        self.finding()
        self.path.write_text(self.path.read_text().replace('stock - 17','max(0, stock - 17)'))
        item,=self.status()['findings']
        self.assertFalse(item['unread'])
        self.assertNotIn('evidence',item)
        self.run_steps(dict(probes=[]),dict(concerns=[]))
        self.assertIn('max(0, stock - 17)',self.prompts[-2])
        self.assertFalse(self.status()['findings'][0]['reproduced'])
        self.assertFalse(self.status()['queue'])

    def test_swapped_or_untracked_source(self):
        self.finding()
        self.path.unlink()
        self.path.symlink_to(self.root/'test_inventory.py')
        self.assertEqual(self.status()['missing'],1)
        self.assertFalse(self.status()['queue'])
        self.path.unlink()
        self.path.write_text('unsent')
        subprocess.run(['git','-C',str(self.root),'rm','--cached','-q','-f','inventory.py'],check=True)
        self.assertEqual(self.status()['missing'],1)
        with patch.object(Request,'infer') as infer:
            self.queue.step()
            infer.assert_not_called()

    def test_foreground_priority_and_resume(self):
        self.start()
        self.run_steps(SCAN)
        entered,release=threading.Event(),threading.Event()
        def stalled(prompt):
            entered.set()
            release.wait(4)
            return json.dumps(PROBE)
        with patch.object(Request,'infer',side_effect=stalled):
            worker=threading.Thread(target=self.queue.step)
            worker.start()
            try:
                self.assertTrue(entered.wait(2))
                active=self.queue.running
                self.chat.action(dict(op='send',mode='off',question='New task'),lambda _:None)
                self.assertTrue(active.cancelled())
            finally:
                release.set()
                worker.join(2)
        self.assertEqual(self.status()['queue'][0]['stage'],'probe')
        self.run_steps(PROBE,FIX)
        self.assertEqual(len(self.status()['findings']),1)

    def test_idle_answer_and_foreground_have_priority(self):
        self.start()
        with patch.object(Request,'infer') as infer:
            self.gate.enter()
            self.queue.step()
            self.gate.leave()
            first=self.gate.reserve()
            self.queue.step()
            self.assertFalse(first.cancelled())
            self.queue.command('pause')
            self.gate.interrupt()
            self.queue.step()
            infer.assert_not_called()
        self.queue.command('start')
        self.run_steps(dict(concerns=[]))
        self.assertFalse(self.status()['queue'])

    def test_clear_and_edits_during_generation(self):
        self.start()
        self.run_steps(SCAN,PROBE)
        def change(prompt):
            self.path.write_text('changed')
            return json.dumps(FIX)
        with patch.object(Request,'infer',side_effect=change):
            self.queue.step()
        self.assertFalse(self.status()['findings'])
        def clear(prompt):
            self.queue.command('clear_all')
            return json.dumps(SCAN)
        with patch.object(Request,'infer',side_effect=clear):
            self.queue.step()
        self.assertFalse(self.status()['enabled'])
        self.assertFalse(self.status()['watched'])

    def test_invalid_evidence_retry_bound(self):
        self.start()
        self.run_steps(SCAN)
        forged=dict(probes=[dict(PROBE['probes'][0],quote='invented')])
        with patch.object(review,'POLL',0):
            self.run_steps(forged,forged,forged)
        self.assertEqual(self.status()['failed'],1)
        self.assertFalse(self.status()['findings'])
        self.assertFalse(self.status()['queue'])
        self.queue.command('retry')
        self.run_steps(PROBE,dict(findings=[]))
        self.assertFalse(self.status()['findings'])

    def test_multiple_flags_and_per_item_clear(self):
        self.start()
        self.queue.add(self.files,['TODO stock','TODO stock','WARN second','WARN password here'])
        self.assertEqual(len(self.status()['queue']),3)
        self.run_steps(PROBE,FIX,
                       dict(probes=[dict(PROBE['probes'][0],case='stock=1',predicted='-16')]),FIX,dict(concerns=[]))
        self.assertNotIn('password here',str(self.prompts))
        first,second=self.status()['findings']
        self.queue.command('recheck_all')
        self.assertEqual(len(self.status()['queue']),2)
        self.queue.command('clear',first['id'])
        self.assertEqual(self.status()['findings'][0]['id'],second['id'])
        self.assertEqual(len(self.status()['queue']),1)
