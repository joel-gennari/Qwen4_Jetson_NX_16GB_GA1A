import json
import unittest
from unittest.mock import Mock

from quality.calculation51 import solve


class Client(unittest.TestCase):
    def test_one_call(self):
        model = Mock()
        model.request.side_effect = [[dict(is_processing=False, n_ctx=32768)], {'tokens':[1]},
                                     '{"op":"calc","expr":"(4+7)*3"}']
        question = 'Calculate (4 + 7) times 3.'
        key, args, answer = solve.solve(question, lambda text: solve.boost_full(model, text))
        self.assertEqual((key, args['op'], answer), ('math', 'calc', '33'))
        path, body, read = model.request.call_args.args
        self.assertEqual((path, read), ('v1/chat/completions', model.read))
        self.assertEqual(body['reasoning_budget_tokens'], 1536)
        self.assertTrue(body['messages'][0]['content'].startswith(question))
        self.assertEqual(model.request.call_count, 3)

    def test_different_adapter(self):
        key, _, answer = solve.solve("Calculate 12 / 4.", lambda _: '{"op":"calc","expr":"12/4"}')
        self.assertEqual((key, answer), ("math", "3"))

    def test_fail_closed(self):
        model = Mock()
        with self.assertRaises(ValueError):
            solve.solve('/plain Calculate 4 + 5.', lambda text: solve.boost_full(model, text))
        model.request.assert_not_called()
        model.request.side_effect = [[dict(is_processing=True, n_ctx=32768)]]
        with self.assertRaises(ValueError):
            solve.solve('/math Calculate 4 + 5.', lambda text: solve.boost_full(model, text))
        model.request.side_effect = [[dict(is_processing=False, n_ctx=32768)], {'tokens':[1]},
                                     json.dumps({'op':'skip'})]
        with self.assertRaises(ValueError):
            solve.solve('/math Calculate 4 + 5.', lambda text: solve.boost_full(model, text))
