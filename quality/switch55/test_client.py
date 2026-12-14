"""Exercise the entire comparison on a synthetic stream without a device."""
import io
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quality.snapshot52.test_client import MockServer
from quality.switch55 import client


class Server(MockServer):
    def __init__(self,root,fault):
        super().__init__(root,fault)
        self.saved = {}
        self.step = 0

    @staticmethod
    def tokenize(text):
        text = re.sub(r'def metric_\d+[^\n]+\n[^\n]+\n\n', 'm'*20,text)
        return MockServer.tokenize(text)

    def action(self,op,name):
        reply = dict(id_slot=0,filename=name)
        self.now += .15
        if op=='save':
            self.saved[name] = self.tokens.copy()
            (self.root/'slots'/name).write_bytes(b'fake-slot')
            self.record('appended the draft state')
            self.record('appended 3 context checkpoint(s)')
            return dict(reply,n_saved=len(self.tokens),n_written=9,timings=dict(save_ms=120))
        if self.fault=='restore-error':
            return dict(error='restore failure')
        self.tokens = self.saved.pop(name)
        self.record('restored the draft state')
        self.record('restored 3 context checkpoint(s)')
        return dict(reply,n_restored=len(self.tokens),n_read=9,timings=dict(restore_ms=130))

    def chat(self,body):
        i = self.step % 6
        case = self.step // 18
        self.step += 1
        self.payloads.append(body)
        ids = self.tokenize(self.render(body['messages']))
        cached = len(self.tokens) if body['cache_prompt'] else 0
        if self.fault=='cache-miss':
            cached = 0
        if ids[:cached]!=self.tokens[:cached]:
            raise AssertionError('mismatched prefix')
        self.tokens = ids
        fresh = len(ids)-cached
        self.now += fresh/1000
        self.record('qwen4_route=coding')
        build,label,limit,cups,mugs = client.CASES[case]
        answer = (7,build,cups+mugs,2*mugs,[label,limit],[cups,mugs])[i]
        if case==1 and self.fault=='wrong' and i==4:
            answer = [limit,label]
        text = json.dumps(answer)
        timing = dict(prompt_ms=fresh,predicted_ms=5,prompt_n=fresh,cache_n=cached,
                      predicted_n=1 if i<4 else 8)
        packet = dict(choices=[dict(delta=dict(content=text),
                     finish_reason='length' if i<4 else 'stop')],timings=timing)
        return io.BytesIO(b'data: '+json.dumps(packet).encode()+b'\ndata: [DONE]\n')


class Switching(unittest.TestCase):
    def trial(self, fault=None):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        server = Server(root,fault)
        timer = patch.object(client.time,'monotonic',server.clock)
        timer.start()
        self.addCleanup(timer.stop)
        return client.Trial(root,server),server

    def test_rotated_matched_trios(self):
        lab, server = self.trial()
        result = lab.run()
        self.assertTrue(result['ok'] and result['smoke_passed'])
        self.assertEqual(result['eligible'],[])
        self.assertEqual(len(server.payloads),72)
        self.assertEqual([r['arm'] for r in result['runs'][3::3]],list(client.ARMS))
        for run in result['runs']:
            self.assertTrue(client.valid(run))
            size = 25000 if run['case'] else 1024
            steps = run['steps']
            self.assertEqual(steps['initial']['fresh'],size)
            self.assertEqual(steps['direct']['reused'],size)
            self.assertEqual(set(run['restores']),{'side','main'} if run['arm']=='snapshot' else set())
            if run['arm']!='full':
                self.assertEqual(steps['side']['fresh'],800)
                self.assertEqual(steps['follow']['reused'],800)
            for step in ('main_return','side_return'):
                self.assertLessEqual(steps[step]['first_from_detour_s'], steps[step]['detour_s']+.00001)
        self.assertNotIn('LABEL',json.dumps(result))
        self.assertNotIn('answer_sha256',json.dumps(result))
        self.assertFalse(list(lab.slots.iterdir()))

    def test_rejected_restore_replays_retained_messages(self):
        lab,server = self.trial('restore-error')
        with self.assertRaisesRegex(client.slot.Rejected,'smoke'):
            lab.run()
        run = lab.report['runs'][-1]
        self.assertEqual(run['fallbacks'],2)
        self.assertFalse(client.valid(run))
        self.assertEqual(run['steps']['main_return']['reused'],0)
        self.assertEqual(run['steps']['side_return']['reused'],0)
        self.assertEqual(len(server.payloads),18)
        self.assertFalse(list(lab.slots.iterdir()))

    def test_prefix_and_slot_boundaries(self):
        self.assertFalse(client.prefix_matches([3,4],[3,5,6]))
        self.assertFalse(client.prefix_matches([3,4],[3,4]))
        self.assertTrue(client.prefix_matches([3,4],[3,4,6]))
        lab,_ = self.trial('cache-miss')
        with self.assertRaisesRegex(client.slot.Rejected,'smoke'):
            lab.run()
        lab,_ = self.trial()
        (lab.slots/'other.bin').touch()
        with self.assertRaisesRegex(client.slot.Rejected,'scratch'):
            lab.run()

    def test_grades(self):
        lab,_ = self.trial('wrong')
        run = lab.run()['runs'][3]
        self.assertFalse(client.valid(run))
        self.assertEqual(run['steps']['main_return']['grade'],'value')
        for text,finish,grade in [('x','stop','format'),('[1,2]','length','cutoff'),
                                  ('[true,2]','stop','format'),('[1,2]','stop','pass')]:
            self.assertEqual(client.grade(text,dict(generated=6,finish=finish),[1,2]),grade)
