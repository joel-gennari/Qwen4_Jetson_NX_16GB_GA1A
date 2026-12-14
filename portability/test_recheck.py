"""Offline, deterministic model fixtures. No benchmark content or model access."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from portability import engines, recheck, workflows


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.config = json.loads(Path(__file__).with_name('loopback.example.json').read_text())
        self.client = engines.engine(self.config)

    def test_replay_and_reversal(self):
        tasks = [dict(id='1', prompt='Find the shortest path.'), dict(id='2', prompt='Calculate 9 plus 2.')]
        def score(answers, path):
            return {k:'pass' if v == 'correct' else 'wrong' for k,v in answers.items()}
        def compare(name, fixed):
            def mock(text):
                if workflows.PLAN in text:
                    return 'work backwards', 'stop', 5
                if workflows.IMPLEMENT in text:
                    self.assertIn('work backwards', text)
                if workflows.CHECK in text:
                    self.assertIn('Untrusted proposed answer', text)
                    return ('correct' if fixed or 'Calculate' in text else 'wrong'), 'stop', 1
                return ('correct' if 'shortest' in text else 'wrong'), 'stop', 1
            with patch.object(self.client, 'request', side_effect=mock):
                result = recheck.evaluate(self.root/name, self.client, tasks, score)
            return dict(experiment='same', results={'toy':result})
        old, new = compare('old', False), compare('new', True)
        self.assertEqual(old['results']['toy']['review']['lost'], ['1'])
        self.assertEqual(old['results']['toy']['review']['won'], ['2'])
        self.assertEqual(recheck.changes(old, new)['toy']['review'], 1)
        self.assertEqual(new['results']['toy']['planned']['calls'], 4)
        with patch.object(self.client, 'request', side_effect=AssertionError):
            self.assertEqual(recheck.evaluate(self.root/'old', self.client, tasks, score),
                             old['results']['toy'])
        new['experiment'] = 'changed'
        with self.assertRaises(ValueError):
            recheck.changes(old, new)

    def test_no_reuse_across_models(self):
        tasks = [dict(id='a', prompt='A')]
        with patch.object(self.client, 'request', return_value=('example', 'stop', None)):
            self.client.generate(self.root, tasks)
        config = dict(self.config, revision='different')
        with self.assertRaises(ValueError):
            engines.engine(config).generate(self.root, tasks)
        with self.assertRaises(ValueError):
            self.client.generate(self.root, [dict(id='a', prompt='B')])

    def test_no_reserved_port_or_message_override(self):
        for settings in (dict(port=8094), dict(port=18094), dict(adapter='unknown'),
                         dict(settings={'messages':[], 'max_tokens':128})):
            with self.assertRaises(ValueError):
                engines.engine(dict(self.config, **settings))

    def test_local_adapter(self):
        with patch.object(engines, 'HTTPConnection') as connect:
            c = connect.return_value
            response = c.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(dict(choices=[dict(
                finish_reason='stop', message=dict(content='final', reasoning_content='unused'))]))
            self.assertEqual(self.client.request('question'), ('final', 'stop', None))
            self.assertEqual(connect.call_args.args, ('127.0.0.1', 8080))
            payload = json.loads(c.request.call_args.args[2])
            self.assertEqual(payload['messages'], [dict(role='user', content='question')])
            self.assertNotIn('qwen4_mode', payload)
            response.status = 302
            with self.assertRaises(RuntimeError):
                self.client.request('question')

    def test_incomplete_plans(self):
        with patch.object(self.client, 'request', return_value=('partial', 'length', 123)):
            scores = recheck.evaluate(self.root, self.client, [dict(id='a', prompt='Find 2 plus 3.')],
                                      lambda a, p: {'a':'pass'})
        for item in scores.values():
            self.assertEqual(item['outcomes'], {'incomplete':1})
