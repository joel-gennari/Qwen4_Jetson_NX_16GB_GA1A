"""Foreground requests preempt model work, even if HTTP headers have not arrived."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest
from unittest.mock import patch

import editor
import server
import review_session
import review_transport
import idle_review


class Slow(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'[{"n_ctx":32768,"is_processing":false}]')

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path=='/tokenize':
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"tokens":[1]}')
            return
        if self.server.streaming:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'data: {"choices":[{"delta":{"reasoning_content":"hidden"}}]}\n')
            self.wfile.flush()
        self.server.started.set()
        self.server.release.wait(4)


class Tests(unittest.TestCase):
    def test_transport_interrupts_without_next_token(self):
        for streaming in (False,True):
            with self.subTest(streaming=streaming),ThreadingHTTPServer(('127.0.0.1',0),Slow) as model:
                model.streaming=streaming
                model.started,model.release=threading.Event(),threading.Event()
                threading.Thread(target=model.serve_forever,daemon=True).start()
                gate=review_session.Gate(model.server_port)
                request=gate.reserve()
                history=[dict(role='user',content='Check this Go code.')]
                observed=[]
                worker=threading.Thread(target=lambda:observed.append(
                    review_session.inspect(request,history,'return true',None,None)))
                worker.start()
                try:
                    self.assertTrue(model.started.wait(2))
                    gate.interrupt()
                    worker.join(1)
                    self.assertFalse(worker.is_alive())
                    self.assertEqual(observed[0]['state'],'cancelled')
                    self.assertEqual(observed[0]['calls'],1)
                    self.assertNotIn('hidden',str(observed))
                finally:
                    model.release.set()
                    model.shutdown()

    def test_cross_client_and_scope(self):
        chat=server.Chat(None)
        api=editor.Editor(None,gate=chat.review_gate)
        self.addCleanup(api.close)
        first=chat.review_gate.reserve()
        with self.assertRaises(ValueError):
            api.handle({})
        self.assertTrue(first.cancelled())
        other=chat.review_gate.reserve()
        with self.assertRaises(ValueError):
            chat.action(dict(op='review'),lambda r:None)
        self.assertTrue(other.cancelled())
        messages=[dict(role='system',content='hidden system'),
                  dict(role='user',content='<task>Do not remove the existing border.</task>'),
                  dict(role='assistant',content='<write_to_file>border: none</write_to_file>'),
                  dict(role='user',content='[write_to_file] Result: WARN: unexpected styling')]
        history,solution=editor.review_context(messages,'Done')
        self.assertNotIn('hidden',str(history)+solution)
        self.assertIn('border: none',solution)
        self.assertEqual(history[0]['content'],'Do not remove the existing border.')
        self.assertIn('WARN:',str(list(review_session.leads(history,solution,None,None))))

    def test_cancelled_work_does_not_publish(self):
        idle=idle_review.IdleReview(None)
        self.addCleanup(idle.cancel)
        gate=review_session.Gate(1)
        req=gate.reserve()
        key=idle.queue('q','answer','',[],request=req,messages=[dict(role='user',content='q')])
        gate.interrupt()
        self.assertEqual(idle.check(key),{'state':'expired'})

    def test_original_context_and_checked_repair(self):
        messages=[dict(role='user',content='Preserve hover styles.'),
                  dict(role='assistant',content='Earlier answer'),
                  dict(role='user',content='Now update the mobile layout. FAIL 320px')]
        plan=dict(ask='Which viewport?',plan='Check mobile rules.')
        local=dict(title='Flag',evidence='Caller mismatch',suggestion='Inspect signature')
        leads=list(review_session.leads(messages,'TODO check borders',plan,local))
        self.assertEqual(len(leads),5)
        self.assertIn('Which viewport?',str(leads))
        self.assertIn('FAIL 320px',str(leads))
        turn=idle_review.Turn('',0,'latest','TODO check borders','',(),messages=messages,finding=local)
        self.assertIn('Preserve hover',turn.repair_prompt())
        self.assertIn('Caller mismatch',turn.repair_prompt())

    def test_helper_shutdown(self):
        with server.serve(None) as http:
            pending=http.chat.review_gate.reserve()
        self.assertTrue(pending.cancelled())

    def test_capacity_and_busy_fail_closed(self):
        for slot in (dict(is_processing=True,n_ctx=32000),dict(is_processing=False,n_ctx=2700)):
            req=review_transport.Request(1)
            with patch.object(req,'request',side_effect=[[slot],dict(tokens=[1])]) as call:
                with self.assertRaises((review_transport.Stopped,ValueError)):
                    req.infer('test')
                self.assertLessEqual(call.call_count,2)
