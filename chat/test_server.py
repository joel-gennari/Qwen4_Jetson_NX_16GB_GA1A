"""Synthetic integration tests. All files, indexes and memory live in a temporary home."""
from pathlib import Path
import io
import json
import os
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch
import server

def fixture(home):
    root=home/'Demo Warehouse'
    root.mkdir()
    subprocess.run(['git','init','-q',str(root)],check=True)
    (root/'inventory.py').write_text('def calculate_reserve(stock):\n    return stock - 17\n')
    (root/'test_inventory.py').write_text('from inventory import calculate_reserve\nassert calculate_reserve(100) == 83\n')
    subprocess.run(['git','-C',str(root),'add','.'],check=True)
    return root

def mock_model(path,data):
    if path=='tokenize':
        return io.BytesIO(json.dumps({'tokens':[1,2,3]}).encode())
    return io.BytesIO(b'data: {"choices":[{"delta":{"content":"83"},"finish_reason":"stop"}],"timings":{"predicted_per_second":41.0}}\n\ndata: [DONE]\n')

class TestChat(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name).resolve()
        env=patch.dict(os.environ,HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.root=fixture(self.home)
        limit=patch.object(server,'capacity',return_value=32768)
        self.capacity=limit.start()
        self.addCleanup(limit.stop)
        self.chat=server.Chat(self.root)
        self.rows=[]
        self.q=dict(question='What is calculate_reserve(100)?',mode='focus')
    def act(self,op,**args):
        self.chat.action(dict(op=op,**args),self.rows.append)
        return self.rows[-1]

    @patch.object(server,'post',side_effect=mock_model)
    def test_reported_failure_budget(self,post):
        def send(text, expected):
            job=dict(question=text, mode='off', think='failure')
            before=post.call_count
            preview=self.act('preview',**job)['context']
            self.assertEqual(preview['budget'],expected)
            self.act('send',preview=preview['digest'],**job)
            self.assertEqual(post.call_count-before,2)  # tokenize and one generation
            data=post.call_args.args[1]
            self.assertEqual(data['chat_template_kwargs']['enable_thinking'],bool(expected))
            self.assertEqual(data.get('reasoning_budget_tokens',0),expected)
        send('Bug: create a regression test',0)
        send('Write a new function that raises AssertionError',0)
        send('Fix the parser.\nFAILED test_parser.py::test_blank - AssertionError',512)
        send('Document the function',0)
        send('Write a test for a failed build.\n0 failed, 2 passed',0)
        send('The tests are failing on empty input.',512)
        send('=== 1 failed, 3 passed in 0.5s ===',512)
        send('Bug: input zero still returns 2',512)
        self.act('reset')
        send('It still fails',0)
        for text in ['It still fails', 'This doesn’t work', 'AssertionError: 4 != 5',
                     'Traceback (most recent call last):', '--- FAIL: TestCount (0.01s)']:
            self.assertEqual(server.reported_failure.select(text,followup=True),'short')
            self.assertEqual(self.chat.plan(text,'off','off')[1]['effort'],'off')
            self.assertEqual(self.chat.plan(text,'off','full')[1]['effort'],'full')

    @patch.object(server,'post',side_effect=mock_model)
    def test_preview_send_reuse_and_memory(self,post):
        self.act('save',text='Warehouse label is Sea Cliff.')
        preview=self.act('preview',**self.q)['context']
        post.assert_not_called()
        self.assertIn('Sea Cliff',preview['notes'])
        self.assertIn('stock - 17',str(preview['files']))
        self.act('send',preview=preview['digest'],**self.q)
        self.assertEqual(self.chat.history[-1]['content'],'83')
        self.assertTrue(all(f['reused'] for f in self.act('preview',**self.q)['context']['files']))
        self.act('send',**self.q)
        self.assertNotIn('stock - 17',self.chat.history[-2]['content'])
        self.act('reset')
        self.chat=server.Chat(self.root)
        state=self.act('state')
        self.assertEqual(state['turns'],0)
        self.assertEqual(len(state['notes']),1)
        self.assertFalse(self.act('forget',id=state['notes'][0]['id'])['notes'])
    @patch.object(server,'post',side_effect=mock_model)
    def test_reverted_file_replaces_intermediate_version(self,post):
        self.act('send',**self.q)
        source=self.root/'inventory.py'
        prior=source.read_text()
        source.write_text(prior.replace('17','18'))
        self.act('send',**self.q)
        self.assertIn('stock - 18',self.chat.history[-2]['content'])
        source.write_text(prior)
        self.act('send',**self.q)
        self.assertIn('stock - 17',self.chat.history[-2]['content'])

    @patch.object(server,'post')
    def test_changed_preview_never_sent(self,post):
        p=self.act('preview',**self.q)['context']
        (self.root/'inventory.py').write_text('def calculate_reserve(x): return x+12')
        with self.assertRaises(ValueError):
            self.act('send',preview=p['digest'],**self.q)
        post.assert_not_called()
    @patch.object(server,'post',return_value=io.BytesIO(b'{"tokens":['+b'1,'*32000+b'1]}'))
    def test_budget(self,post):
        with self.assertRaisesRegex(ValueError,'Context full'):
            self.act('send',**self.q)
        self.assertFalse(self.chat.history)
        self.assertEqual(post.call_count,1)
    @patch.object(server,'post',side_effect=mock_model)
    def test_propose_only_after_send_and_save_by_choice(self,post):
        rule='Order IDs must be unique.'
        q=dict(question=rule+' Can you review this function?',mode='off')
        self.act('preview',**q)
        self.assertFalse(self.act('state')['proposals'])
        self.assertEqual(self.act('send',**q)['proposals'],[rule])
        self.assertFalse(self.act('state')['notes'])
        self.assertFalse(self.act('dismiss',text=rule)['proposals'])
        self.assertFalse(self.act('state')['notes'])
        self.act('send',**q)
        self.assertFalse(self.act('reset')['proposals'])
        self.act('send',**q)
        state=self.act('save',text=rule+' Check imports.',original=rule)
        self.assertFalse(state['proposals'])
        self.chat=server.Chat(self.root)
        self.assertEqual(self.act('state')['notes'][0]['text'],rule+' Check imports.')
        self.assertFalse(self.act('state')['proposals'])

    @patch.object(server,'post')
    def test_profile_change_between_turns(self,post):
        def fake(path,data):
            if path=='tokenize':
                return io.BytesIO(json.dumps({'tokens':[1]*33000}).encode())
            return mock_model(path,data)
        post.side_effect=fake
        self.capacity.return_value=40960
        self.act('send',**self.q)
        self.capacity.return_value=32768
        with self.assertRaisesRegex(ValueError,'Context full'):
            self.act('send',**self.q)
        self.assertEqual(len(self.chat.history),2)

    @patch.object(server,'post',side_effect=mock_model)
    def test_reply_limit_uses_remaining_context_without_dropping_history(self,post):
        for used,expected in [(2000,16384),(16384,16384),(20000,12768),(29696,3072)]:
            with patch.object(self.chat,'count',return_value=used):
                history=list(self.chat.history)
                self.act('send',question='More detail',mode='off',think='short')
                payload=post.call_args.args[1]
                self.assertEqual(payload['messages'][:-1],history)
                self.assertEqual(payload['max_tokens'],expected)
                self.assertEqual(payload['reasoning_budget_tokens'],512)
                self.assertEqual(next(r for r in reversed(self.rows) if 'tokens' in r)['reply_limit'],expected)
        with patch.object(self.chat,'count',return_value=29697),self.assertRaisesRegex(ValueError,'Context full'):
            self.act('send',question='More detail',mode='off',think='short')
        self.assertEqual(post.call_count,4)

    @patch.object(server,'retrieve',return_value={'selection':[]})
    def test_related_is_opt_in(self,search):
        for mode in ('focus','wide','related'):
            self.act('preview',question='How are costs calculated?',mode=mode)
            self.assertEqual(search.call_args.kwargs['expand'],mode=='related')
        self.act('preview',question='What about the above?',mode='off')
        self.assertEqual(search.call_count,3)

    @patch.object(server,'post')
    def test_think_opt_in_and_separate_reasoning(self,post):
        def fake(endpoint,payload):
            if endpoint=='tokenize': return mock_model(endpoint,payload)
            self.assertTrue(payload['chat_template_kwargs']['enable_thinking'])
            self.assertEqual((payload['reasoning_budget_tokens'],payload['max_tokens']),(1536,16384))
            first=b'data: {"choices":[{"delta":{"reasoning_content":"private-fixture"}}]}\n\n'
            return io.BytesIO(first+mock_model(endpoint,payload).read())
        post.side_effect=fake
        self.assertTrue(self.act('send',think=True,**self.q)['thought'])
        self.assertNotIn('private-fixture',str(self.rows)+str(self.chat.history))
        self.assertEqual(self.chat.history[-1]['content'],'83')

    @patch.object(server,'post',side_effect=mock_model)
    def test_thinking_modes(self,post):
        with patch.dict(os.environ, QWEN4_EXPERIMENTAL_AUTO='0'):
            self.chat=server.Chat(self.root)
            with self.assertRaises(ValueError):
                self.act('send',think='auto',**self.q)
            post.assert_not_called()
        with patch.dict(os.environ, QWEN4_EXPERIMENTAL_AUTO='1'):
            self.chat=server.Chat(self.root)
            self.assertTrue(self.act('state')['auto_trial'])
        for mode, text, expected in [
            ('auto','Rename a variable','off'),
            ('auto','Review this code','short'),
            ('auto','Diagnose a deadlock','full'),
            ('auto','What is `deadlock`?','off'),
            ('auto','Show a title. ```debug this race```','off'),
            ('auto','word '*35,'short'), ('auto','word '*100,'full'),
            ('full','Hello','full'), ('off','Diagnose a deadlock','off'),
            ('short','Debug this','short'), (False,'Debug this','off')
        ]:
            q=dict(question=text,mode='off',think=mode)
            preview=self.act('preview',**q)['context']
            self.assertEqual(preview['effort'],expected)
            self.act('send',**q)
            payload=post.call_args.args[1]
            self.assertEqual(payload['chat_template_kwargs']['enable_thinking'],expected!='off')
            self.assertEqual(payload['max_tokens'],16384)
            self.assertEqual(payload.get('reasoning_budget_tokens'),{'off':None,'short':512,'full':1536}[expected])
        post.reset_mock()
        for bad in [1,{},'deep',None]:
            with self.assertRaises(ValueError):
                self.act('send',think=bad,**self.q)
        post.assert_not_called()

    @patch.object(server,'post',side_effect=mock_model)
    def test_native_low_only_when_explicit(self,post):
        with patch.dict(os.environ,QWEN4_EXPERIMENTAL_LOW='0'):
            self.chat=server.Chat(self.root)
        self.assertFalse(self.act('state')['low_trial'])
        with self.assertRaises(ValueError):
            self.act('send',think='low',**self.q)
        post.assert_not_called()
        with patch.dict(os.environ,QWEN4_EXPERIMENTAL_LOW='1',QWEN4_EXPERIMENTAL_AUTO='0'):
            self.chat=server.Chat(self.root)
        self.assertTrue(self.act('state')['low_trial'])
        self.assertFalse(self.act('state')['auto_trial'])
        preview=self.act('preview',think='low',**self.q)['context']
        self.assertEqual((preview['effort'],preview['budget']),('low',1536))
        self.act('send',think='low',**self.q)
        low=post.call_args.args[1]
        self.assertTrue(low['chat_template_kwargs']['enable_thinking'])
        self.assertEqual((low['reasoning_budget_tokens'],low['max_tokens']),(1536,16384))
        self.assertEqual(low['reasoning_effort'],'low')
        self.assertNotIn('presence_penalty',low)
        for mode in ('full','short','off'):
            self.act('send',think=mode,**self.q)
            self.assertNotIn('reasoning_effort',post.call_args.args[1])

    def test_explicit_fix_recall(self):
        self.act('save',kind='fix',text='Retry reserve only after clearing the lease.')
        self.act('reset')
        self.assertEqual(self.act('state')['notes'][0]['kind'],'fix')
        self.assertIn('Verified fix',self.act('preview',**self.q)['context']['notes'])
        self.assertFalse(self.act('preview',mode='off',question='Show labels')['context']['notes'])

    @patch.object(server,'post',side_effect=mock_model)
    def test_scoped_fix_preview_send(self,post):
        text='Cancel the timer before retry.'
        self.act('save',kind='fix',text=text,scope='Billing.retry')
        self.assertNotIn(text,self.act('preview',mode='off',question='Mail.retry')['context']['notes'])
        q=dict(mode='off',question='Check Billing.retry')
        preview=self.act('preview',**q)['context']
        self.assertIn(text,preview['notes'])
        done=self.act('send',preview=preview['digest'],**q)
        self.assertIn(text,post.call_args.args[1]['messages'][0]['content'])
        self.assertLessEqual(done['stages']['first_final_s'],done['stages']['total_s'])
        self.assertIsNone(done['stages']['prompt_ms'])

    def test_browser_files_stay_with_running_helper(self):
        files={'/':'index.html','/app.js':'app.js','/folders.js':'folders.js','/documents.js':'documents.js','/app.css':'app.css','/preview.html':'preview.html'}
        def update(version):
            for name in files.values():
                (self.home/name).write_text(version+name)

        def check(http,version):
            for path,name in files.items():
                worker=threading.Thread(target=http.handle_request)
                worker.start()
                with server.local.open(http.origin+path,timeout=3) as response:
                    self.assertEqual(response.read().decode(),version+name)
                    policy=response.headers['Content-Security-Policy']
                    if path=='/preview.html':
                        self.assertIn('sandbox allow-scripts;',policy)
                        self.assertNotIn('allow-same-origin',policy)
                        self.assertIn("default-src 'none'",policy)
                        self.assertNotIn("connect-src",policy)
                    else:
                        self.assertNotIn('unsafe-inline',policy)
                        self.assertNotIn('unpkg.com',policy)
                        self.assertIn("form-action 'none'",policy)
                worker.join()

        with patch.object(server,'HERE',self.home):
            update('first ')
            with server.serve(None) as original:
                update('second ')
                with server.serve(None) as current:
                    check(original,'first ')
                    check(current,'second ')

    def test_loopback(self):
        with server.serve(self.root) as http:
            thread=threading.Thread(target=http.serve_forever,daemon=True)
            thread.start()
            try:
                url='http://'+http.host
                for query in ('','?unpkg.com','?cdn.jsdelivr.net','?unpkg.com,cdn.jsdelivr.net'):
                    with server.local.open(url+'/preview.html'+query) as resp:
                        policy=resp.headers['Content-Security-Policy']
                        for site in ('unpkg.com','cdn.jsdelivr.net'):
                            self.assertEqual(site in policy,site in query)
                with self.assertRaises(urllib.error.HTTPError) as invalid:
                    server.local.open(url+'/preview.html?example.org')
                self.assertEqual(invalid.exception.code,404)
                invalid.exception.close()
                for origin,token in [('https://example.org',http.key),(url,'invalid'),(url,http.key)]:
                    req=urllib.request.Request(url+'/api',b'{"op":"state"}',{'Origin':origin,'X-Session':token})
                    if token!=http.key or origin!=url:
                        with self.assertRaises(urllib.error.HTTPError) as err: server.local.open(req)
                        self.assertEqual(err.exception.code,403)
                        err.exception.close()
                    else:
                        with server.local.open(req) as resp: self.assertEqual(json.load(resp)['name'],self.root.name)
            finally: http.shutdown()

if __name__=='__main__': unittest.main()
