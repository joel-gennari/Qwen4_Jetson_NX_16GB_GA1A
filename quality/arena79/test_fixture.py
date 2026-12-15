"""Offline harness checks with no device connection or model output execution."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ga1a_worker import jobs
from quality.arena79 import pack, repair, task


class Example(unittest.TestCase):
    def test_package(self):
        page = pack.pack()
        self.assertNotIn(' src=', page)
        self.assertNotIn(' href=', page)
        self.assertIn("default-src 'none'", page)
        self.assertEqual(page.count("'sha256-"), len(pack.SCRIPTS)+1)
        self.assertEqual(page.count('<script>'), len(pack.SCRIPTS))

    def test_scaffold(self):
        plan = task.plan()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()/'project'
            task.scaffold(root)
            self.assertEqual(jobs.validate(plan), sorted(p.name for p in root.iterdir()))
            self.assertEqual(sum(len(s['reads'])==2 for s in plan['steps']), 4)
            bundle = root.parent/'bundle'
            repair.build(bundle, root)
            proc = subprocess.run([sys.executable, '-B', '-c',
                                   'import task,json; print(json.dumps(task.plan()))'],
                                  cwd=bundle, check=True, capture_output=True, text=True)
            followup = json.loads(proc.stdout)
            self.assertEqual(len(jobs.validate(followup)), 5)
            self.assertTrue(all(s['reads']=='dependencies' and s['source_only']
                                for s in followup['steps']))
