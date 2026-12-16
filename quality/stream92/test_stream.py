import json
import unittest
from dataclasses import replace
from unittest.mock import Mock
from chat.stream_sections import Cutoff, Gateway, revise, _read
from quality.stream92 import cases


class StreamTests(unittest.TestCase):
    def test_revision(self):
        for name, fmt in [
            ('python', '{}{} = {}'),
            ('javascript', 'const {}{} = {};'),
            ('css', '--{}{}: {}px;'),
        ]:
            old, new = (cases.plan(name, b) for b in (False, True))

            def block(a, b, key):
                return ''.join(fmt.format(key, n, n) + '\n' for n in range(a, b))

            stable = block(100, 300, 'PORT_')
            tail = block(300, 320, 'AUX_')
            stale = stable + block(300, 301, 'TEST_') + 'partial'

            def run(draft, generate, plan=old):
                return revise(
                    plan,
                    new,
                    draft,
                    generate,
                    check_prefix=cases.valid,
                    check_complete=lambda p, t: cases.valid(p, 2, t),
                )

            gen = Mock(return_value=tail)
            result = run(stale, gen)
            self.assertEqual(result.text, stable + tail)
            self.assertEqual(result.kept_lines, 200)
            gen.assert_called_once_with(new.prompt(1))
            self.assertNotIn('PORT_100', repr(result))
            for draft, plan in [
                (stable[:-1], old),
                (stale.replace('110', '999'), old),
                (stale, replace(old, scope='other')),
                (stale, replace(old, instruction='new')),
                (stale, replace(old, sections=(('changed', 200), old.sections[1]))),
            ]:
                gen = Mock(return_value=stable + tail)
                self.assertEqual(run(draft, gen, plan).kept_lines, 0)
                gen.assert_called_once_with(new.prompt())
            result = run(stale, Mock(side_effect=['wrong', stable + tail]))
            self.assertTrue(result.fallback)
            self.assertEqual(result.kept_lines, 0)
            with self.assertRaises(ValueError):
                run(stale, Mock(return_value='bad'))
            with self.assertRaises(TimeoutError):
                run(stale, Mock(side_effect=TimeoutError))

    def test_stream(self):
        def event(delta, stop=None):
            return (
                b'data: '
                + json.dumps(dict(id='one', choices=[dict(delta=delta, finish_reason=stop)])).encode()
            )

        parts = [event({'content': 'abc\n'}), event({'content': 'x'}), event({}, 'stop'), b'data: [DONE]']
        self.assertEqual(_read(parts, 1), ('abc\n', 'one'))
        self.assertEqual(_read(parts, 0), ('abc\nx', 'one'))
        for r in [parts[:2], parts[:-1], [event({'tool_calls': []})]]:
            with self.assertRaises(ValueError):
                _read(r, 0)

        with self.assertRaises(Cutoff):
            _read([event({}, 'length'), parts[-1]], 0)

    def test_middle_change(self):
        old = cases.plan('functions', False)
        new = cases.plan('functions', True)

        def group(start, end, op):
            return ''.join(f'def shift_{n}(x):\n    return x {op} {n}\n' for n in range(start, end))

        first = group(100, 150, '+')
        rest = group(150, 200, '-') + group(200, 210, '+')
        gen = Mock(return_value=rest)
        result = revise(
            old,
            new,
            group(100, 201, '+'),
            gen,
            check_prefix=cases.valid,
            check_complete=lambda p, t: cases.valid(p, 3, t),
        )
        gen.assert_called_once_with(new.prompt(1))
        self.assertEqual(result.kept_lines, 100)
        self.assertEqual(result.text, first + rest)
        self.assertFalse(cases.valid(new, 3, group(100, 210, '+')))
        self.assertFalse(cases.valid(new, 1, first.replace('x + 100', 'other(x)')))

    def test_gateway_boundaries(self):
        for port in [0, 8094, 18094, -1, '1234']:
            with self.assertRaises(ValueError):
                Gateway(port, 'key')
        with self.assertRaises(ValueError):
            Gateway(42000, 'key\n')
        for prompt in ['', ' /read-pair', '<task>text']:
            with self.assertRaises(ValueError):
                Gateway(42000, 'key').stream(prompt)

    def test_change_callback(self):
        old = cases.plan('javascript', False)
        api = Gateway(42000, 'dummy')
        parts = []

        def send(prompt, *, on_chunk):
            self.assertEqual(prompt, old.prompt())
            self.assertFalse(on_chunk('stable\n'))
            self.assertTrue(on_chunk('changed'))
            return 'stable\nchanged', 'one'

        api.stream = send
        api.finished = Mock(return_value={'status': 'interrupted'})

        def stop(part):
            parts.append(part)
            return len(parts) == 2

        draft = api.draft(old, stop)
        self.assertTrue(draft.interrupted)
        self.assertEqual(draft.text, ''.join(parts))
        self.assertNotIn('stable', repr(draft))
        api.finished.assert_called_once_with('one')
        api.stream = Mock(return_value=('finished', 'two'))
        with self.assertRaises(RuntimeError):
            api.draft(old, stop)
        api.finished.return_value = {'status': 'stop'}
        self.assertFalse(api.draft(old, stop).interrupted)

    def test_disposable_gateway(self):
        from http.server import ThreadingHTTPServer
        from ga1a_os import headless, live
        from ga1a_os.test_live import Model
        from unittest.mock import patch
        import threading
        import sys

        with patch.dict(sys.modules):
            sys.modules.pop('lab', None)
            _, editor = headless.gateway_modules()
            with ThreadingHTTPServer(('127.0.0.1', 0), Model) as model:
                model.calls, model.budgets, model.hints = [], [], []
                model.finish = threading.Event()
                model.finish.set()
                model.signal = False
                threading.Thread(target=model.serve_forever, daemon=True).start()
                try:
                    with editor.serve('disposable', model_port=model.server_port, idle=False) as server:
                        server.engine.live = live.Live(editor, server.engine)
                        api = Gateway(server.server_port, 'disposable')
                        visible = []
                        result = api.draft(cases.plan('css', True), visible.append)
                        self.assertFalse(result.interrupted)
                        self.assertEqual(result.text, 'answer')
                        self.assertEqual(visible, ['answer'])
                        self.assertEqual(model.calls, ['answer'])
                        with self.assertRaises(RuntimeError):
                            Gateway(server.server_port, 'wrong').generate('hello')
                finally:
                    model.shutdown()

    def test_read_change_mid_fragment(self):
        chunk = dict(id='one', choices=[dict(delta=dict(content='old line\npar'), finish_reason=None)])

        def events():
            yield b'data: ' + json.dumps(chunk).encode()
            self.fail('Read past cancellation')

        text, ident = _read(events(), 0, lambda value: value.endswith('par'))
        self.assertEqual((text, ident), ('old line\npar', 'one'))

    def test_untrusted_validator_and_changed_spec(self):
        spec = cases.plan('css', True)
        stale = replace(spec, instruction='different stylesheet')
        self.assertFalse(cases.valid(stale, 1, ''.join(f'--PORT_{n}: {n}px;\n' for n in range(100, 300))))
        gen = Mock(return_value='arbitrary text')
        with self.assertRaises(ValueError):
            revise(
                spec, spec, 'draft\n' * 200, gen, check_prefix=lambda *_: 'yes', check_complete=lambda *_: 1
            )
        gen.assert_called_once_with(spec.prompt())
