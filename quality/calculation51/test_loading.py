"""Explicit operation selection with scripted replies and local data only."""
from io import StringIO
import json
import unittest
from unittest.mock import Mock, patch

from quality.calculation51 import calculator, solve
from quality.calculation51.examples import EXAMPLES
from quality.calculation51.test_schedule import CALL, question


class Selection(unittest.TestCase):
    def test_operation_and_reference_filtering(self):
        text = 'Use "abc" and "XXX" with 1, 2, 3.\n\nA 0 4\nB 3 0\nKeep  this line intact.'
        full = calculator.prompt(text)
        header, *lines, skip = full.removeprefix(text+'\n').splitlines()
        self.assertIn('"op":"skip"', skip)
        sources = calculator.sources(text)
        self.assertEqual(list(sources), ['T1', 'T2', 'V1', 'M1'])
        kinds = dict(stride='T', runs='T', subsets='V', tour='M', calc='', observe='')
        self.assertEqual(len(lines), len(sources)+len(kinds))
        for op, kind in kinds.items():
            with self.subTest(op=op):
                selected = '@'+op+' '+text
                wanted = {k: v for k, v in sources.items() if k[0] == kind}
                self.assertEqual(calculator.sources(selected), wanted)
                refs = [line for line in lines if line.split(' = ')[0] in wanted]
                description, = [line for line in lines if line.startswith('{"op":"'+op+'"')]
                self.assertEqual(calculator.prompt(selected),
                                 '\n'.join([text, header, *refs, description, skip]))
        self.assertEqual(calculator.prompt(text), full)
        self.assertTrue(calculator.prompt('Discuss @calc in prose.').startswith('Discuss @calc in prose.'))

    def test_one_call_per_selection(self):
        jobs = question('(B,1,1),(A,0,3)')
        self.assertEqual(calculator.prompt('@schedule '+jobs), calculator.prompt(jobs))
        for text, call, answer in EXAMPLES+[(jobs, json.loads(CALL), '[3,4]')]:
            with self.subTest(op=call['op']):
                request = '@'+call['op']+'\n'+text
                generate = Mock(return_value=json.dumps(call))
                _, operation, result = solve.solve(request, generate)
                if call['op'] == 'schedule':
                    generate.assert_not_called()
                else:
                    generate.assert_called_once_with(calculator.prompt(request))
                self.assertEqual((operation, result), (call, answer))
                self.assertEqual(calculator.run(request, generate.return_value, accept_lists=False), answer)

    def test_invalid_selector_or_missing_input_stops_before_dispatch(self):
        jobs = question('(A,0,2)')
        generate = Mock()
        for request in ['@', '@calc  ', '@Calc 1', '@calc: 1', '@unknown 1', '@skip 1',
                        '@calc @runs "abc"', '@calc /plain 3', ' @stride 1,2,3',
                        '@runs no token', '@tour 1 2\n3 4 5', '@subsets 5000,1,2',
                        '@schedule 2+3', '@calc '+jobs, '@schedule '+jobs+' Reverse ties.',
                        '@schedule '+question('(A,0,0)'), '@calc '+'1'*16384]:
            with self.subTest(request=request[:50]):
                self.assertIsNone(solve.domain(request))
                with self.assertRaises(ValueError):
                    calculator.prompt(request)
                with self.assertRaises(ValueError):
                    solve.solve(request, generate, explicit=True)
                self.assertIsNone(calculator.run(request, '{"op":"calc","expr":"1"}'))
        generate.assert_not_called()

    def test_no_fallback_or_second_call(self):
        text = 'Use "abc".'
        stride = '{"op":"stride","text":"T1","first":1,"step":1}'
        self.assertEqual(calculator.run(text, stride), 'abc')
        for reply in [stride, '{"op":"skip"}', '{"op":"calc","expr":"1"}',
                      '{"op":"runs","text":"T2","char":"b"}',
                      '{"op":"stride","op":"runs","text":"T1","char":"b"}']:
            generate = Mock(return_value=reply)
            with self.assertRaises(ValueError):
                solve.solve('@runs '+text, generate)
            generate.assert_called_once()

    def test_cli_stdin(self):
        with patch('sys.argv', ['solve']), patch('sys.stdin', StringIO('@calc 8/6\n')), \
                patch('sys.stdout', new_callable=StringIO) as out, \
                patch('sys.stderr', new_callable=StringIO) as err, \
                patch.object(solve, 'boost_full', return_value='{"op":"calc","expr":"8/6"}') as call:
            solve.main()
        call.assert_called_once()
        self.assertEqual(call.call_args.args[1], calculator.prompt('@calc 8/6\n'))
        self.assertEqual(out.getvalue(), '4/3\n')
        self.assertIn('"op": "calc"', err.getvalue())

    def test_explicit_text_copy_binds_only_to_the_original(self):
        for n in range(1, 33):
            word = 'a' * n + 'B'
            question = f'@runs Find runs of a in "{word}" alongside "other".'
            ref = next(k for k, value in calculator.sources(question).items() if value == word)
            reply = json.dumps(dict(op='runs', text=word, char='a'))
            generate = Mock(return_value=reply)
            _, operation, answer = solve.solve(question, generate)
            self.assertEqual((operation['text'], answer), (ref, str(n)))
            generate.assert_called_once()
            self.assertIsNone(calculator.run(question, reply))
            self.assertIsNone(calculator.resolve(question[6:], reply))
            self.assertIsNone(calculator.resolve(question, reply.replace(word, word.lower())))
        for word in ('T9', 'V1', 'T11'):
            reply = json.dumps(dict(op='stride', text=word, first=1, step=2))
            self.assertIsNone(calculator.resolve(f'@stride Use "{word}"', reply))
