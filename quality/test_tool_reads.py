"""Check the fixed two-file grading boundary without running a client."""
import unittest
from quality.tool_reads.trial import CASES, lookup


class Pairs(unittest.TestCase):
    def test_protocol(self):
        for case in CASES:
            left, right, a, b = case
            reads = [f'<read_file><path>{name}</path></read_file>' for name in case[:2]]
            done = f'<attempt_completion><result>{a},{b}</result></attempt_completion>'
            for paired in (False, True):
                replies = iter(([''.join(reads)] if paired else reads)+[done])

                def post(body):
                    self.assertEqual('/read-pair' in body['messages'][1]['content'], paired)
                    reply = next(replies)
                    if reply == done:
                        for value in (a,b):
                            self.assertIn('CODE='+value,str(body))
                    return reply, 'stop'
                self.assertEqual(lookup(case,paired,post),('pass',[2] if paired else [1,1]))
            for reply in [done, reads[0]*2, reads[0]+'extra', '<read_file><path>other</path></read_file>']:
                self.assertNotEqual(lookup(case,True,lambda _: (reply,'stop'))[0],'pass')
            self.assertEqual(lookup(case,True,lambda _: (done,'length'))[0],'cutoff')
