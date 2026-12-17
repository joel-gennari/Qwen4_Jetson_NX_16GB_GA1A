import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from quality.ista127 import bundle, phases


class Acceptance(unittest.TestCase):
    def test_stages(self):
        rows = [(4,1,'reason'),(4,1,'reason'),(8,4,'answer'),(8,4,'reason'),(12,4,'answer')]
        p = phases.split(rows,12,4)
        self.assertEqual(p['reason'][1],1)
        self.assertEqual(p['unknown'][3],1)
        self.assertEqual(p['answer'][0],1)
        for bad in (rows[2:],rows+[(12,5,'other')],rows[::-1],[(4,5,'answer')]):
            self.assertIsNone(phases.split(bad,12,4))

    def test_isolation(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/'test'
            bundle.build(out)
            subprocess.run(['bash','-n',out/'run'],check=True)
            self.assertEqual((out/'run').read_text().count('\nowner_idle\n'),2)
            tasks = json.loads((out/'tasks.json').read_text())
            self.assertEqual(len(tasks),12)
            for i in range(0,12,2):
                a,b = tasks[i:i+2]
                self.assertEqual(a['prompt'],b['prompt'])
                self.assertEqual((a['budget'],b['budget']), (512,0) if i%4 else (0,512))
            for p in out.glob('*.py'):
                compile(p.read_text(),p.name,'exec')

    def test_phase_validation(self):
        from quality.ista127.report import phases as group
        marks = [(4,2,'answer'),(8,2,'reason'),(12,6,'answer')]
        row = dict(proposed=12,accepted=6,phases=phases.split(marks,12,6))
        self.assertEqual(group([row])['answer']['reached'],[2,2,1,1])
        mixed = group([row,dict(row,name='x',phases=None)])
        self.assertEqual(mixed['excluded'],['x'])
        self.assertEqual(mixed['excluded_proposals'],12)
        self.assertEqual(mixed['answer']['steps'],2)
        with self.assertRaises(ValueError):
            group([dict(row,accepted=7)])
