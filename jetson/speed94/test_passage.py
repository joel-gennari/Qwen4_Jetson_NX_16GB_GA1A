from types import SimpleNamespace
import unittest

from jetson.speed94 import passage


class Fixture:
    history = transcript = ()

    def __init__(self, server):
        self.server = server

    def count(self, messages):
        return 10

    def generate(self, payload):
        body = self.server.post('v1/chat/completions', payload)
        assert not body['cache_prompt']
        return '', 'stop', dict(prompt_n=20, cache_n=0, predicted_ms=500, predicted_n=25, prompt_ms=100)

    def action(self, body, emit):
        self.server.capacity()
        self.count([])
        self.generate(dict(cache_prompt=True))
        matches = [(old,new) for _, _, old, new, _ in passage.CASES if old in body['text']]
        (old,new), = matches
        emit(dict(document=body['text'].replace(old,new)))


class TestPassage(unittest.TestCase):
    def test_pairs(self):
        server = SimpleNamespace(post=lambda path, body: body, capacity=lambda: 32768)
        server.Chat = lambda _: Fixture(server)
        rows = list(passage.measure(server))
        totals = passage.summary(rows)
        for group in totals.values():
            self.assertEqual(group['exact'], 3)
            self.assertEqual(group['generation_tps'], 50)
        with self.assertRaises(ValueError):
            passage.summary(rows[:-1])
        rows[1]['cache_n'] = 1
        with self.assertRaises(ValueError):
            passage.summary(rows)
