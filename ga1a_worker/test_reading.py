"""Scope and delivery tests. Only disposable data is used."""
from pathlib import Path
import tempfile
import unittest

from ga1a_worker import engine, jobs, reading
from ga1a_worker.test_engine import Model


def fixture():
    steps = []
    for name in ('unrelated', 'map', 'player', 'move'):
        needs = {'move': ['player', 'map'], 'player': ['unrelated']}.get(name, [])
        path = name+'.js'
        steps.append(dict(id=name, target=path, needs=needs, reads='dependencies',
                          source_only=True, work='Write the module.',
                          checks=[dict(id=name, path=path, contains='const ')]))
    return dict(goal='Build modules', rules=[], steps=steps, integration=steps[-1]['checks'])


class Grouping(unittest.TestCase):
    def test_direct_inputs_and_retry(self):
        plan = fixture()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()/'project'
            root.mkdir()
            for step in plan['steps']:
                (root/step['target']).write_text('\n')
            q = jobs.Queue(root.parent/'queue')
            key = q.submit(root, plan, allow_read=True, allow_edits=True)['id']
            stub = Model('const a=0;', 'const m=1;', 'const p=2;', 'move.js\nconst bad=3;')
            for _ in range(4):
                engine.serve(q, stub, once=True)
            self.assertEqual((root/'move.js').read_text(), '\n')
            self.assertEqual(stub.sent[-1]['files'],
                             {'move.js':'\n', 'player.js':'const p=2;\n', 'map.js':'const m=1;\n'})
            retry = Model('```js\nconst bad=1;\n```', 'const v=3;')
            engine.serve(q, retry, drain=True)
            self.assertEqual([m['last_failed_checks'] for m in retry.sent],
                             [['remove_filename_header'], ['remove_markdown_fence']])
            self.assertEqual(engine.control(q, key, 'status')['status'], 'complete')
            self.assertEqual((root/'move.js').read_text(), 'const v=3;\n')

    def test_refuse_invalid_groups(self):
        for key, bad in [('reads', 'all'), ('source_only', 1), ('needs', ['move']),
                         ('needs', ['map','map']), ('needs', ['unknown'])]:
            p = fixture()
            p['steps'][-1][key] = bad
            with self.assertRaises(ValueError):
                jobs.validate(p)

    def test_untrusted_suggestions(self):
        class Stub:
            def prepare(self, messages, **options):
                return messages

            def complete(self, messages):
                return self.reply, {}
        model = Stub()
        for reply in ('[1,1]', '[false]', '[-1]', '[2]', '["secret"]', '[0,1,2]', 'text', '{}'):
            model.reply = reply
            self.assertIsNone(reading.suggest(model, 'task', ['one','two'])[0])
        model.reply = '[1,0]'
        self.assertEqual(reading.suggest(model, 'task', ['one','two'])[0], ['two','one'])
        self.assertEqual(reading.suggest(None, 'task', []), ([], {}))

    def test_preview_cli(self):
        from io import BytesIO, StringIO
        from unittest.mock import patch
        import json
        with patch('sys.argv', ['reading', '--allow-metadata']), \
                patch('sys.stdin') as stdin, patch('sys.stdout', new_callable=StringIO) as out, \
                patch('ga1a_worker.provider.LocalModel') as model:
            stdin.buffer = BytesIO(b'{"work":"step","candidates":["a","b"]}')
            model.return_value.complete.return_value = ('[1,0]', {})
            reading.main()
            self.assertEqual(json.loads(out.getvalue())['suggested_reads'], ['b','a'])
            stdin.buffer = BytesIO(b'{"work":"step","candidates":["a","b"]}')
            model.return_value.complete.return_value = ('[8]', {})
            with patch('sys.stderr', new_callable=StringIO), self.assertRaises(SystemExit):
                reading.main()
