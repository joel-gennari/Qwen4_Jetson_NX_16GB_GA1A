import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ga1a_os.bundle import build
from ga1a_os.capture import prefixes


class Capture(unittest.TestCase):
    def test_checkpoint_replay(self):
        attempt = b'accepted 21/48 draft tokens (restore checkpoint)\n'
        replay = b'accepted 22/22 draft tokens\n'
        counters = {'draft_n':48, 'draft_n_accepted':21}
        self.assertEqual(prefixes(attempt + replay, counters)['rounds'], 1)
        for extra in (b'', replay.replace(b'22', b'21'), replay + replay, attempt):
            with self.assertRaises(ValueError):
                prefixes(attempt + extra, counters)

    def test_jobs_and_runtime(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp)/'bundle'
            build(output)
            jobs = json.loads((output/'tasks.json').read_text())
            self.assertEqual([j['task'][0] for j in jobs],
                             ['stock','calendar','tiles','runsort','sphere','quota','cart','events','rename_key'])
            self.assertEqual(sum(j['expected']['draft_n_accepted'] for j in jobs[:6]),4177)
            pins = (output/'runtime.sha256').read_text()
            self.assertIn('  boost72.sha256\n',pins)
            with self.assertRaises(FileExistsError):
                build(output)

    def test_positions(self):
        text = b'accepted  0/ 4 draft tokens\naccepted  3/ 4 draft tokens\naccepted  5/12 draft tokens'
        result = prefixes(text, {'draft_n':20, 'draft_n_accepted':8})
        self.assertEqual(result, dict(rounds=3, proposed=[3]*4, accepted=[2,2,2,1], longer_than_four=1))
        for data in (b'', text[:-5], text+text, text.replace(b'0/',b'6/')):
            with self.assertRaises(ValueError):
                prefixes(data, {'draft_n':20, 'draft_n_accepted':8})
