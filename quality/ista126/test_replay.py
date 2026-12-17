import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from quality.ista126 import bundle


class Replay(unittest.TestCase):
    def test_isolated_schedule(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/'replay'
            bundle.build(out)
            subprocess.run(['bash','-n',out/'run'],check=True)
            run = (out/'run').read_text()
            self.assertIn(bundle.RECEIPT,run)
            self.assertEqual(run.count('\narm '),1)
            self.assertIn('arm 1 tuned 4 0',run)
            self.assertIn('trap restore EXIT',run)
            self.assertNotIn('.private',(out/'client.py').read_text())
            self.assertIn('ista124/full',(out/'trial.py').read_text())
            for path in out.glob('*.py'):
                compile(path.read_text(),path.name,'exec')
            jobs = json.loads((out/'tasks.json').read_text())
            self.assertEqual(len(jobs),6)
            self.assertEqual({j['arm'] for j in jobs},{'guided512'})

    def test_only_matching_grades(self):
        from quality.ista126.report import ORIGINAL, compare
        original = list(map(json.loads,(ORIGINAL/'1.jsonl').read_text().splitlines()))
        rows = [r for r in original if r['arm'] in ('smoke','guided512')]
        for row in rows[2:]:
            row.update(generation_ms=1000,accepted=6,proposed=10)
        self.assertEqual(compare(rows)['previous_failures'],['choose_jobs'])
        for change in (dict(thought=False),dict(answer_sha256='bad'),dict(accepted=11)):
            with self.assertRaises(ValueError):
                compare(rows[:-1]+[dict(rows[-1],**change)])
