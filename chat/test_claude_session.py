"""No real source, service, credentials or project data."""
import http.client
import json
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

import claude_protocol as protocol
import claude_session as session
from quality.clients53.test_claude import supported


def stream(value):
    return [b'data: '+json.dumps(event).encode() for event in protocol.events(value,800,10)]


class Model:
    def __init__(self, tokens=800):
        self.tokens = tokens
        self.calls = []
        self.closed = False

    def __call__(self,path,payload=None):
        self.calls.append(path)
        if path=='/slots':
            return [dict(is_processing=False,n_ctx=32768)]
        if path==protocol.COUNT:
            return dict(input_tokens=self.tokens)
        if payload['model']!='qwen4' or payload['max_tokens']!=3072 or payload['temperature']!=0:
            raise ValueError('Wrong model parameters.')
        text = json.dumps(payload['messages'])
        if 'RIVER-937' not in text:
            return stream(dict(file_path='fixture.txt'))
        return stream('937' if 'digits' in text else 'RIVER-937')

    def cancel(self):
        self.closed=True


class Protocol(unittest.TestCase):
    def test_complete_calls_only(self):
        read = dict(file_path='fixture.txt')
        result,count = protocol.visible(stream(read),Path('/fixture.txt'))
        self.assertEqual(result,dict(file_path='/fixture.txt'))
        self.assertEqual(count,10)
        for rejected in [stream(dict(file_path='../other')),stream(dict(file_path='fixture.txt',extra=1)),
                         stream(''),stream('answer')[:-1],stream('<think>hidden</think>'),
                         stream(read)+stream(read),stream(read)[:1]]:
            with self.assertRaises(ValueError):
                protocol.visible(rejected,Path('/fixture.txt'))

    def test_http_controls(self):
        model = Model()
        with protocol.serve(Path('/fixture.txt'),False,model) as (url,broker):
            def request(route,body,key):
                conn = http.client.HTTPConnection('127.0.0.1',int(url.split(':')[-1]),timeout=3)
                try:
                    conn.request('POST',route,json.dumps(body),{'Authorization':'Bearer '+key})
                    with conn.getresponse() as response:
                        return response.status
                finally:
                    conn.close()
            body=dict(model='qwen4',stream=True,tools=[dict(name='Read')],
                      messages=[dict(role='user',content='Read fixture.txt')])
            for route,req,key in [('/v1/other',body,broker.key),(protocol.MESSAGES,body,secrets.token_hex()),
                                  (protocol.MESSAGES,dict(body,tools=[]),broker.key),
                                  (protocol.MESSAGES,dict(body,model='other'),broker.key)]:
                self.assertGreaterEqual(request(route,req,key),400)
            self.assertFalse(model.calls)
            self.assertEqual(request(protocol.COUNT,body,broker.key),200)
            model.tokens=32768-3072+1
            self.assertEqual(request(protocol.MESSAGES,body,broker.key),400)
            self.assertNotIn(protocol.MESSAGES,model.calls)
            self.assertIn('32K',broker.error)
        self.assertTrue(model.closed)

    def test_no_extra_tools(self):
        peer = Model()
        broker = protocol.Broker(peer,Path('/fixture.txt'),False)
        body = dict(model='qwen4',stream=True,tools=[dict(name='Read')],
                    messages=[dict(role='user',content='Read fixture.txt')])
        broker.forward(protocol.MESSAGES,body)
        with self.assertRaises(ValueError):
            broker.forward(protocol.MESSAGES,body)
        self.assertEqual(peer.calls.count(protocol.MESSAGES),1)

    def test_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            source = base/'select'
            source.write_text('example')
            (base/'link').symlink_to(source)
            for invalid in [Path('link'),source,Path('../select'),Path('.')]:
                with self.assertRaises(ValueError):
                    session.selection(base,invalid)
            root,path = session.selection(base,Path('select'))
            self.assertEqual(session.read(root,path)[0],b'example')
            source.write_bytes(b'\x00')
            with self.assertRaises(ValueError):
                session.read(root,path)
            with patch.object(Path,'home',return_value=base):
                with self.assertRaises(ValueError),session.workspace('../other',None):
                    self.fail()
        self.assertEqual(session.display('hello\x1b[0m'),'hello?[0m')

    @unittest.skipUnless(supported(),'Requires macOS, sandbox-exec and npm Claude Code')
    def test_real_client_against_mock_and_resume(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as home,patch.object(Path,'home',return_value=Path(home)):
            source = Path(home)/'selected'
            source.write_text('RIVER-937')
            data,identity = session.read(Path(home),source)
            first,second = Model(),Model()
            with session.workspace('demo',None) as work:
                result = session.ask(work,data,identity,'Give the marker.',model=first,timeout=15)
                self.assertTrue(result=='RIVER-937')
                self.assertFalse((work/'project/fixture.txt').exists())
            with session.workspace(None,'demo') as work:
                with self.assertRaisesRegex(ValueError,'changed'):
                    session.ask(work,data,'changed','again',resume=True,model=second,timeout=15)
                result = session.ask(work,data,identity,'Give the digits.',resume=True,model=second,timeout=15)
                self.assertTrue(result=='937')
            self.assertEqual(first.calls.count(protocol.MESSAGES),2)
            self.assertEqual(second.calls.count(protocol.MESSAGES),1)
