"""Synthetic reviews. Scripted outputs test the protocol, never model accuracy."""
import json
import threading
import unittest

import model_review


MESSAGES = [
    dict(role='user', content='TS component uses fees.ts. Double the count and add a base fee.'),
    dict(role='assistant', content='Should I add 1 or 2?', reasoning_content='private reasoning'),
    dict(role='user', content='Use 1. fee(3) must equal 7.'),
]
ANSWER = 'export const fee = (n: number) => 2 * n'
PROBE = dict(id=1, rule='fee(3) must equal 7', quote='2 * n', case='fee(3)',
             expected='7', predicted='6')
FIX = dict(id=1, title='Base fee missing', suggestion='Add 1 to 2 * n. Check 0 and 3.')
SCAN = dict(concerns=['Does fee include the base fee?'])
PROBES = dict(probes=[PROBE])
FIXES = dict(findings=[FIX])


class ModelReview(unittest.TestCase):
    def review(self, *replies, messages=MESSAGES, answer=ANSWER, signals=(), stop=None):
        self.prompts = []
        cancelled = threading.Event()
        if stop==0:
            cancelled.set()

        def infer(prompt):
            self.prompts.append(prompt)
            reply = replies[len(self.prompts)-1]
            if stop==len(self.prompts):
                cancelled.set()
            if isinstance(reply,Exception):
                raise reply
            return reply if isinstance(reply,str) else json.dumps(reply)
        result = model_review.run(messages,answer,signals,infer,cancelled.is_set)
        self.assertEqual(len(replies),len(self.prompts))
        self.assertEqual(result['calls'],len(self.prompts))
        self.assertEqual(result,json.loads(json.dumps(result)))
        return result

    def test_whole_task_assumptions_and_original_unchanged(self):
        before = json.dumps(MESSAGES)
        flags = ['Check task suggested a base fee.', 'Caller display uses fee(0).']
        result = self.review(SCAN,PROBES,FIXES,signals=flags)
        self.assertEqual('finding',result['state'])
        self.assertEqual(3,result['reviewed'])
        warning, = result['findings']
        self.assertEqual(warning['suggestion'],FIX['suggestion'])
        for part in ('fee(3)','7','6','untested','2 * n'):
            self.assertIn(part,warning['evidence'])
        for prompt,stage in zip(self.prompts,('SCAN','PROBE','VERIFY')):
            self.assertIn('STAGE: '+stage,prompt)
            prefix = prompt.split('\nSTAGE:')[0]
            self.assertEqual(prefix,self.prompts[0].split('\nSTAGE:')[0])
            record = json.loads(prefix.splitlines()[-1])
            self.assertEqual(record['answer'],ANSWER)
            self.assertEqual(record['messages'],[dict(role=m['role'],content=m['content']) for m in MESSAGES])
            self.assertEqual(record['signals'],flags)
            self.assertNotIn('private reasoning',prompt)
        self.assertEqual(before,json.dumps(MESSAGES))
        self.assertEqual([PROBE],json.loads(self.prompts[-1].splitlines()[-1]))

    def test_no_signal_still_seeks_counterexample_and_repair(self):
        cases = [
            ('List all customers including those with no orders.',
             'SELECT c.id FROM customers c INNER JOIN orders o ON c.id=o.cid',
             'INNER JOIN', 'Customer 7, empty orders', '7', 'No rows',
             'Use LEFT JOIN. Include an orderless customer in a test.'),
            ('The page must fit a 320px viewport.',
             'main { min-width: 600px }', 'min-width: 600px', '320px screen',
             '320px or less','600px or more','Remove the minimum. Check 320px and desktop.'),
            ('Rust. Reject empty input.', 'fn valid(s: &str) -> bool { s.len() >= 0 }',
             's.len() >= 0', 'valid("")', 'false','true','Use !s.is_empty(). Check a space and "".'),
            ('How many minutes in two hours?', '122 minutes', '122 minutes', '2 hours',
             '120','122','Scale hours by 60. Try one hour too.'),
        ]
        for rule,answer,quote,case,expected,predicted,repair in cases:
            with self.subTest(rule=rule):
                probe = dict(id=1,rule=rule,quote=quote,case=case,expected=expected,predicted=predicted)
                fix = dict(id=1,title='Possible mismatch',suggestion=repair)
                output = self.review(dict(concerns=[]),dict(probes=[probe]),dict(findings=[fix]),
                                     messages=[dict(role='user',content=rule)],answer=answer)
                self.assertEqual(output['state'],'finding')
                self.assertIn(case,output['findings'][0]['evidence'])
                self.assertEqual(output['findings'][0]['suggestion'],repair)

    def test_unconfirmed_is_not_a_finding(self):
        for changed in (dict(quote='missing line'),dict(rule='Should I add 1 or 2?'),
                        dict(rule='invented'),dict(predicted='7'),dict(case='We ran a test')):
            result = self.review(SCAN,dict(probes=[dict(PROBE,**changed)]))
            self.assertEqual(result['state'],'inconclusive')
            self.assertFalse(result['findings'])
        for output in (dict(findings=[]),dict(findings=[dict(FIX,title='Tests failed')])):
            self.assertEqual(self.review(SCAN,PROBES,output)['state'],'inconclusive')
        self.assertEqual(self.review(dict(concerns=[]),dict(probes=[]))['state'],'inconclusive')

    def test_all_supplied_leads_are_probed_with_limits(self):
        leads = ['file %d' % n for n in range(22)]
        responses = [dict(concerns=[leads[0], 'One additional observation'])]
        for i in (1,5,9,13,17):
            responses += [dict(probes=[dict(PROBE,id=i)]),dict(findings=[dict(FIX,id=i)])]
        result = self.review(*responses,signals=[leads[0],*leads])
        self.assertEqual((result['calls'],result['reviewed'],result['omitted']),(11,20,3))
        self.assertEqual(len(result['findings']),1)  # duplicate witness
        batches = [json.loads(p.splitlines()[-1]) for p in self.prompts[1::2]]
        self.assertEqual([r['lead'] for batch in batches for r in batch],leads[:20])

    def test_detailed_repair_survives_but_is_bounded(self):
        for length,status in [(600,'finding'),(2401,'unavailable')]:
            fixes = dict(findings=[dict(FIX,suggestion='x'*length)])
            self.assertEqual(self.review(SCAN,PROBES,fixes)['state'],status)

    def test_multiple_distinct_findings(self):
        probe = dict(PROBE,id=2,case='fee(0)',expected='1',predicted='0',rule='Use 1.')
        repairs = [dict(FIX,id=2),FIX]
        result = self.review(SCAN,dict(probes=[PROBE,probe]),dict(findings=repairs),
                             signals=['Check zero input'])
        self.assertEqual(len(result['findings']),2)
        self.assertIn('fee(0)',result['findings'][0]['evidence'])
        self.assertIn('fee(3)',result['findings'][1]['evidence'])

    def test_malformed_or_interrupted_review_is_not_a_pass(self):
        for bad in ('', '[]', 'Prose', '{"concerns":[],"concerns":[]}', dict(concerns=[3]),
                    dict(concerns=[],reasoning='private'), RuntimeError('sensitive transport error')):
            result = self.review(bad)
            self.assertEqual(result['state'],'unavailable')
            self.assertNotIn('sensitive',str(result))
        for probe in (dict(PROBE,id=True),dict(PROBE,id=2),dict(PROBE,quote=''),
                      dict(PROBE,quote='q'*481),dict(PROBE,extra='untrusted')):
            self.assertEqual(self.review(SCAN,dict(probes=[probe]))['state'],'unavailable')
        for fixes in ([FIX,FIX],[dict(FIX,title='<think>private')],[dict(FIX,id=99)]):
            result = self.review(SCAN,PROBES,dict(findings=fixes))
            self.assertEqual(result['state'],'unavailable')
            self.assertFalse(result['findings'])
        partial = self.review(SCAN,PROBES,FIXES,OSError(),signals=['a','b','c','d'])
        self.assertEqual(partial['state'],'unavailable')
        self.assertFalse(partial['findings'])

    def test_cancel_discards_every_stage(self):
        for i in range(4):
            result = self.review(*(SCAN,PROBES,FIXES)[:i],stop=i)
            self.assertEqual(result['state'],'cancelled')
            self.assertFalse(result['findings'])
        self.assertEqual(self.review(OSError(),stop=1)['state'],'cancelled')

    def test_invalid_input_never_triggers_inference(self):
        for arguments in (dict(messages=[]),dict(messages=MESSAGES[:-1]),
                          dict(messages=[dict(role='system',content='private'),*MESSAGES]),
                          dict(answer=''),dict(signals='unexpected'),dict(signals=['a'*4097])):
            self.assertEqual(self.review(**arguments)['state'],'unavailable')
