"""Compare the opt-in lab iterator with the frozen device payloads."""
import unittest

from ista.repair import repair_branches
from quality.ista108.client import request
from quality.ista110.bundle import verified
from quality.ista110.plan import schedule


class Requests(unittest.TestCase):
    def test_every_stop_point(self):
        cases, arms = verified('branch')
        for case in cases:
            payload = {job['arm']: request(job) for job in schedule([case], arms)}
            for middle in (False, True):
                order = [('direct', 'direct')]
                if middle:
                    order.append(('focused', 'focused0'))
                order.append(('guided', 'guided512'))
                for winner in [None] + [style for style, _ in order]:
                    flow = repair_branches(case.prompt, include_focused=middle)
                    current = next(flow)
                    for i, (style, arm) in enumerate(order):
                        self.assertEqual(current, payload[arm])
                        if style == winner or i == len(order)-1:
                            with self.assertRaises(StopIteration) as end:
                                flow.send(style == winner)
                            self.assertEqual(end.exception.value, winner)
                            break
                        current = flow.send(False)

    def test_ambiguous_signals_stop_the_trial(self):
        with self.assertRaises(ValueError):
            next(repair_branches('task', include_focused=1))
        for status in (0, 1, 'pass', None, {}, []):
            flow = repair_branches('task', include_focused=False)
            next(flow)
            with self.assertRaises(ValueError):
                flow.send(status)
