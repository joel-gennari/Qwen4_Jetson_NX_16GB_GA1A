"""Disposable document requests. No model, user files, or generated markup execution."""
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

import server

EDIT = dict(op='document', format='txt', text='Harbour closed.\n', instruction='Change closed to open.')


def completion(text='Harbour open.\n', stop='stop', done=True, **fields):
    chunk = dict(content=text, reasoning_content='private', **fields)
    row = dict(choices=[dict(delta=chunk, finish_reason=stop)])
    return BytesIO(b'data: ' + json.dumps(row).encode() + b'\n' + (b'data: [DONE]\n' if done else b''))


class Documents(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for mock in (patch.dict(os.environ, HOME=str(self.root)),
                     patch.object(server, 'capacity', return_value=32768)):
            mock.start()
            self.addCleanup(mock.stop)
        post = patch.object(server, 'post', side_effect=self.model)
        self.post = post.start()
        self.addCleanup(post.stop)
        self.chat = server.Chat(None)
        self.rows = []
        self.tokens = 20
        self.reply = completion()

    def model(self, path, payload):
        if path == 'tokenize':
            return BytesIO(json.dumps(dict(tokens=[1]*self.tokens)).encode())
        self.assertEqual(path, 'v1/chat/completions')
        return self.reply

    def test_document_is_independent(self):
        self.chat.history = [dict(role='user', content='other chat')]
        self.chat.transcript = [['prior', 'answer']]
        self.chat.source = {'secret': 'key'}
        self.chat.pending_review = ('review', 'stop', False)
        self.chat.background = True
        before = json.dumps(self.chat.state())
        self.chat.root = self.root
        with patch.object(server.memory, 'recent') as notes, patch.object(server, 'retrieve') as retrieve, \
             patch.object(self.chat.idle, 'queue') as idle:
            self.chat.action(EDIT, self.rows.append)
        notes.assert_not_called()
        retrieve.assert_not_called()
        idle.assert_not_called()
        self.assertEqual(self.rows, [dict(document='Harbour open.\n')])
        self.assertEqual(self.post.call_count, 2)
        sent = self.post.call_args.args[1]
        self.assertEqual([m['role'] for m in sent['messages']], ['system','user'])
        self.assertNotIn('other chat', str(sent))
        self.assertNotIn('secret', str(sent))
        self.assertIn(EDIT['instruction'], sent['messages'][1]['content'])
        self.assertTrue(sent['messages'][1]['content'].endswith(EDIT['text']))
        self.assertFalse(sent['chat_template_kwargs']['enable_thinking'])
        self.assertNotIn('tools', sent)
        self.chat.root = None
        self.assertEqual(before, json.dumps(self.chat.state()))
        self.assertEqual(self.chat.history, [dict(role='user', content='other chat')])
        self.assertEqual(self.chat.source, {'secret':'key'})
        self.assertEqual(self.chat.review_gate.active, 0)

    def test_inputs_before_model(self):
        for fields in (dict(text='☀'*16385),dict(text=''),dict(text='a\0b'),dict(text='\udfff'),
                       dict(instruction=' '),dict(instruction='é'*2049),dict(text=1),
                       dict(format='docx'),dict(format=[]),dict(attachments=[]),dict(path='secret.md'),
                       dict(history=[]),dict(idle_review=True),dict(question='write')):
            with self.subTest(fields=list(fields)), self.assertRaises(ValueError):
                self.chat.action(dict(EDIT, **fields), self.rows.append)
        self.chat.pending_check = ('pending',)
        with self.assertRaises(ValueError):
            self.chat.action(EDIT, self.rows.append)
        self.post.assert_not_called()
        self.assertEqual(self.rows, [])

    def test_budget(self):
        self.tokens = 32000
        with self.assertRaisesRegex(ValueError, 'room'):
            self.chat.action(EDIT, self.rows.append)
        self.assertEqual(self.post.call_count, 1)
        self.tokens = 26000
        self.chat.action(dict(EDIT, text='☀'*16384, instruction='é'*2048), self.rows.append)
        self.assertEqual(self.post.call_args.args[1]['max_tokens'], 32768-26000-256)

    def test_partial_or_invalid_stream_never_published(self):
        for stream in (completion(stop='length'),completion(done=False),completion(stop=None),
                       completion(''),completion('  '),completion('abc\0'),completion('☀'*16385),
                       completion(tool_calls=[{}]),completion('```txt\nunfinished'),
                       BytesIO(b'data: {"error":"secret"}\n'),BytesIO(b'data: secret\n')):
            self.reply = stream
            with self.assertRaises((ValueError, RuntimeError)) as caught:
                self.chat.action(EDIT, self.rows.append)
            self.assertNotIn('secret', str(caught.exception))
            self.assertFalse(self.rows)
            self.assertFalse(self.chat.history)
            self.assertFalse(self.chat.review_gate.active)

    def test_wrappers_and_boundaries(self):
        valid = '<!doctype html>\n<html><body>Harbour open.</body></html>'
        self.reply = completion('```html\n'+valid+'\n```')
        self.chat.action(dict(EDIT, format='html'), self.rows.append)
        self.assertEqual(self.rows, [dict(document=valid)])
        for text in ('<html>cut off', '<html><script>cut off</html>', '<html><style></html>',
                     valid+valid, 'Preface\n'+valid, valid+'\nDone'):
            with self.assertRaises(ValueError):
                server.document_result(text,valid,'html')
        fenced = '```python\nx = 1\n```\n'
        self.assertEqual(server.document_result(fenced,fenced,'md'), fenced)

    def test_disconnected(self):
        flags = iter((False, True))
        with self.assertRaises(RuntimeError):
            self.chat.action(EDIT, self.rows.append, disconnected=lambda: next(flags))
        self.assertTrue(self.reply.closed)
        self.assertFalse(self.chat.review_gate.active)
        self.assertEqual(self.rows, [])

    def test_authenticated_foreground_request(self):
        with server.serve(None) as http:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            def send(key):
                req = urllib.request.Request(http.origin+'/api', json.dumps(EDIT).encode(),
                                             {'Origin':http.origin, 'X-Session':key})
                with server.local.open(req, timeout=3) as stream:
                    return [json.loads(row) for row in stream]
            try:
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    send('invalid')
                self.assertEqual(caught.exception.code, 403)
                caught.exception.close()
                with http.chat.lock:
                    self.assertIn('error', send(http.key)[0])
                self.post.assert_not_called()
                self.assertEqual(send(http.key), [dict(document='Harbour open.\n')])
                self.assertEqual(http.chat.state()['transcript'], [])
            finally:
                http.shutdown()
                thread.join()
