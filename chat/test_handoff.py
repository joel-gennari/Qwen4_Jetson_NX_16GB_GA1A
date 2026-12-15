"""Exercise the public command against a disposable authenticated count endpoint."""
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest

import editor
from test_request_usage import Provider


RECORD = dict(goal='Compare parcel labels.', rules=['Keep the prefix "LOT-".'],
              verified='Checked the format.', blockers='None', next_step='Report the value.',
              current={'label.txt': 'LOT-omega'}, pending=False)


class Handoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = ThreadingHTTPServer(('127.0.0.1', 0), Provider)
        cls.model.capacity = 32768
        threading.Thread(target=cls.model.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.model.server_close)
        cls.addClassCleanup(cls.model.shutdown)
        cls.api = cls.enterClassContext(editor.serve('fixture', model_port=cls.model.server_port,
                                                     idle=False))

    def setUp(self):
        self.model.measured = []
        self.model.requests = []
        self.model.count = lambda _: 29696

    def command(self, record, key='fixture', *flags):
        run = subprocess.run([sys.executable, '-B', '-m', 'chat.handoff', '--model', 'qwen4-off',
                              '--port', str(self.api.server_port), *flags],
                             cwd=Path(__file__).resolve().parents[1],
                             env=dict(os.environ, GA1A_KEY=key), text=True, timeout=10,
                             input=record if isinstance(record, str) else json.dumps(record),
                             capture_output=True)
        self.assertFalse(self.model.requests)
        self.assertNotIn(RECORD['goal'], run.stderr)
        return run

    def test_count_only_matches_reviewed_text(self):
        run = self.command(RECORD)
        self.assertEqual(run.returncode, 0, run.stderr)
        measured, = self.model.measured
        self.assertFalse(measured['chat_template_kwargs']['enable_thinking'])
        self.assertIn(run.stdout.rstrip('\n'), editor.text(measured['messages'][-1]))
        for value in (RECORD['goal'], *RECORD['rules'], 'label.txt', 'LOT-omega'):
            self.assertIn(value, run.stdout)

    def test_same_step_keeps_each_tasks_rule(self):
        first = self.command(RECORD)
        second = self.command(dict(RECORD, rules=['Remove the prefix.']))
        again = self.command(RECORD)
        self.assertEqual(first.stdout, again.stdout)
        self.assertIn(RECORD['next_step'], second.stdout)
        self.assertNotIn(RECORD['rules'][0], second.stdout)
        self.assertIn('Remove the prefix.', second.stdout)
        self.assertNotIn('Remove the prefix.', again.stdout)
        self.assertEqual(len(self.model.measured), 3)

    def test_reject_incomplete_or_ambiguous_records_before_count(self):
        for data in (dict(RECORD, pending=True), dict(RECORD, pending=0),
                     dict(RECORD, current={}), dict(RECORD, rules='text'),
                     json.dumps(RECORD)[:-1] + ', "pending": false}', '{'):
            run = self.command(data)
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(run.stdout, '')
        self.assertFalse(self.model.measured)

    def test_no_partial_handoff_on_error(self):
        self.model.count = lambda _: 29697
        denied = self.command(RECORD, key='wrong')
        invalid = self.command(RECORD, key='fixture\ninvalid')
        self.assertNotIn('fixture', invalid.stderr)
        overflow = self.command(RECORD)
        self.model.count = lambda _: 1200
        unsafe = self.command(dict(RECORD, current={'a': '\x1b[2J'}))
        for run in (denied, invalid, overflow, unsafe):
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(run.stdout, '')
        self.assertIn('401', denied.stderr)
        self.assertIn('cannot fit', overflow.stderr)
        self.assertIn('control characters', unsafe.stderr)

    def test_cline_whitespace_round_trip(self):
        from chat.handoff import cline_line
        original = dict(RECORD, current={'cost.py': 'def price(x):\n    return "a  b" + x\n',
                                         'notes': 'α\t β @/no/image.png </other>'})
        plain = self.command(original).stdout.rstrip('\n')
        wire = self.command(original, 'fixture', '--cline').stdout.strip()
        self.assertTrue(plain)
        self.assertEqual(wire, cline_line(plain))
        self.assertEqual(wire, ' '.join(wire.split()))
        self.assertNotIn('@', wire)
        self.assertNotIn('/', wire)
        frame = '<task>\n'+wire+'\n</task>'
        env = '<environment_details>fixture</environment_details>'
        for content in (frame+'\n'+env, [dict(type='text', text=frame), dict(type='text', text=env)]):
            body = dict(model='qwen4', messages=[dict(role='system', content='System'),
                        dict(role='user', content=content), dict(role='assistant', content='OK'),
                        dict(role='user', content=frame)])
            before = json.dumps(body)
            actual = editor.payload(body)['messages']
            self.assertEqual(editor.text(actual[1]), '<task>\n'+plain+'\n</task>\n'+env)
            self.assertEqual(actual[3]['content'], frame)
            self.assertEqual(before, json.dumps(body))

    def test_reject_malformed_envelope(self):
        from chat.handoff import cline_line
        wire = cline_line('Original request\nDo work')
        for content in ('<task>'+wire.replace('Do work', 'Edited')+'</task>',
                        '<task>'+wire, '<task>GA1A-HANDOFF-1 bad</task>'):
            with self.assertRaisesRegex(ValueError, 'Invalid Cline handoff'):
                editor.payload(dict(model='qwen4', messages=[dict(role='user', content=content)]))
        with self.assertRaises(ValueError):
            cline_line('Original request\n</task>')
        direct = dict(model='qwen4', messages=[dict(role='user', content=wire)])
        self.assertEqual(editor.payload(direct)['messages'], direct['messages'])
