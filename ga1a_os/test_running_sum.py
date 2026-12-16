"""Check incremental additions against an independent whole-expression calculation."""
import os
from pathlib import Path
import random
import unittest
from unittest.mock import patch, Mock

from ga1a_os import terminal
from ga1a_os.running_sum import RunningSum
from ga1a_os.typing_preview import Preview


class RunningTests(unittest.TestCase):
    def test_update_last_number_and_rewind(self):
        calc = RunningSum()
        for text, answer in [('1',1), ('1 +',None), ('1 + 1',2), ('1 + 10',11),
                             ('1 + 10 +',None), ('1 + 10 + 1',12), ('1 + 10 + 1?',12),
                             ('1 + 10 + 15 =',26), ('1 + 10 +',None), ('1 + 10',11),
                             ('1 + 1',2), ('8 + 1',9), ('3+04',7), ('5 +',None)]:
            status, rows = calc.update('Calculate '+text)
            self.assertEqual(calc.answer, None if answer is None else str(answer))
            if answer is None:
                self.assertEqual(status, 'Subtotal')
            else:
                self.assertEqual(rows,[str(answer)])
        self.assertEqual(calc.subtotal,5)
        self.assertEqual(calc.prefix,'Calculate 5 +')

    def test_falls_back_and_forgets(self):
        calc = RunningSum()
        for text in ['123', '2026-12-16', '16/12/26', '123.45', 'calculate 1 2', 'calculate 1 + apples',
                     '2**8', '1/0)', '1e3+2', '2(3)', '4//2', '1+2 for lunch', '1.2.3+4',
                     '('*40+'1+2'+')'*40, '*'.join(['9'*128]*6),
                     'calculate 1+1 in binary','calculate 1 + 2? extra','calculate 1 ++ 2',
                     'calculate 1 + ...', 'calculate 1 + 2\n+3', 'calculate 2=7',
                     'calculate ' + '8'*129, 'calculate ' + '1+'*2050 + '1']:
            calc.update('calculate 1 + 2')
            self.assertIsNone(calc.update(text))
            self.assertIsNone(calc.answer)
            self.assertEqual(calc.prefix, '')

    def test_live_precedence_and_correction(self):
        runtime = Mock()
        preview = Preview(runtime, [], direct=True)
        self.addCleanup(preview.close)
        for text, expected in [('1', None), ('1+', None), ('1+1', '2'), ('1+1+', None),
                               ('1+1+1', '3'), ('1+1+1*', None), ('1+1+1*2', '4'),
                               ('1+1+1*20', '22'), ('1+1+1', '3'), ('(1+1+1)*2', '6'),
                               ('1+1+1*2', '4')]:
            preview.update(text)
            self.assertIsNone(preview.due)
            self.assertEqual(preview.local_answer(text), expected)
            if expected:
                self.assertEqual(preview.snapshot()[1], [expected])
        preview.update('1+1+1*2 in binary')
        self.assertIsNone(preview.local_answer('1+1+1*2'))
        self.assertIsNotNone(preview.due)
        preview.cancel()
        runtime.session.assert_not_called()

    def test_exact_mixed_arithmetic(self):
        calc = RunningSum()
        for text, expected in [('1+1+1*2', '4'), ('calculate -5+6', '1'),
                               ('1 + 3 * 4', '13'), ('0.1+.2', '0.3'), ('2/3', '2/3'),
                               ('2/3*3', '2'), ('8 ÷ 4 × 2', '4'), ('5−2−1', '2'),
                               ('calculate 8/2/2', '2'), ('-(.5 + 1.5)*4?', '-8'),
                               ('2 / (3 - 3)', 'Cannot divide by zero.'), ('1+1', '2')]:
            self.assertEqual(calc.update(text)[1], [expected], text)
            self.assertEqual(calc.answer, expected)

    def test_mixed_edits_never_use_a_stale_sum(self):
        rand = random.Random(88)
        calc = RunningSum()
        for _ in range(1000):
            a, b, c, d = [rand.randrange(1, 500) for _ in range(4)]
            for text, expected in [(f'{a}+{b}', a+b), (f'{a}+{b}*{c}', a+b*c),
                                   (f'{a}+{b}*{c}-{d}', a+b*c-d),
                                   (f'({a}+{b})*{c}-{d}', (a+b)*c-d),
                                   (f'{a}+{b}+{d}', a+b+d)]:
                calc.update(text)
                self.assertEqual(calc.answer, str(expected), text)

    def test_edits_match_full_recalculation(self):
        rand = random.Random(87)
        calc = RunningSum()
        numbers = [10**127, 1]
        for _ in range(1000):
            index = rand.randrange(len(numbers))
            if rand.randrange(5)==0:
                numbers[index] = rand.randrange(1000)
            elif rand.randrange(4)==0:
                del numbers[index+1:]
            else:
                numbers.append(rand.randrange(10000))
            calc.update('CALCULATE '+ ' + '.join(map(str,numbers)))
            self.assertEqual(calc.answer,str(sum(numbers)))

    def test_hundreds_of_additions_no_model_or_full_reparse(self):
        runtime = Mock()
        preview = Preview(runtime, [], direct=True)
        self.addCleanup(preview.close)
        text = 'calculate'
        preview.update(text)
        self.assertIsNone(preview.due)
        for i in range(1, 501):
            text += ' 1'
            preview.update(text)
            self.assertIsNone(preview.due)
            self.assertEqual(preview.local_answer(text), str(i))
            text += ' +'
            preview.update(text)
            self.assertEqual(preview.addition.subtotal, i)
            self.assertEqual(preview.addition.prefix, text)
        runtime.session.assert_not_called()

    def test_submit_cancel_change_and_pending(self):
        text = 'Calculate 1 + 1'
        runtime = Mock()
        preview = Preview(runtime, [], direct=True)
        self.addCleanup(preview.close)
        preview.update(text)
        self.assertIsNone(preview.due)
        self.assertEqual(preview.local_answer(text),'2')
        self.assertIsNone(preview.local_answer(text+' + 2'))
        preview.update(text+' +')
        self.assertIsNone(preview.local_answer(text+' +'))
        self.assertIsNone(preview.due)
        preview.update(text)
        preview.cancel()
        self.assertIsNone(preview.local_answer(text))
        runtime.session.assert_not_called()
        for direct, history in ((False,[]),(True,[dict(content='GA1A decision abc')])):
            other = Preview(runtime, history, delay=10, direct=direct)
            try:
                other.update(text)
                self.assertIsNone(other.local_answer(text))
            finally:
                other.close()

    def test_terminal_modes_and_history(self):
        calls = []
        steps = iter(['calculate 1+1','/live checked','/live on','/new','/exit'])

        def read(preview):
            calls.append((preview.direct, list(preview.history)))
            command = next(steps)
            preview.update(command)
            return command

        with patch.dict(os.environ,TERM='xterm'), patch.object(terminal,'status'), \
                patch.object(terminal.sys.stdin,'isatty',return_value=True), \
                patch.object(terminal.sys,'stdout',Mock(encoding='utf-8',isatty=lambda:True)), \
                patch.object(Path,'is_file',lambda p:p.name=='live-typing'), \
                patch('ga1a_os.composer.read_prompt',side_effect=read):
            runtime = Mock()
            terminal.main(runtime)
            runtime.session.assert_not_called()
        self.assertEqual([c[0] for c in calls],[True,True,False,True,True])
        self.assertEqual(calls[1][1],[dict(role='user',content='calculate 1+1'),dict(role='assistant',content='2')])
        self.assertEqual(calls[-1][1],[])
