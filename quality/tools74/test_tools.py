from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quality.tools74 import callers, live


class Trial(unittest.TestCase):
    def test_inputs(self):
        for line in Path('quality/tools74/frozen.sha256').read_text().splitlines():
            expected, name = line.split()
            self.assertEqual(sha256(Path(name).read_bytes()).hexdigest(), expected)
        jobs = callers.jobs()
        self.assertEqual(len(jobs), 8)
        for i, job in enumerate(jobs):
            first, second = job['requests']
            self.assertEqual(first[0], 'traced' if i % 2 else 'index')
            self.assertNotEqual(first[0], second[0])
            for arm, body, budget in job['requests']:
                self.assertEqual(budget, 512)
                self.assertIn(callers.fixture(i)[1], body)
                if arm == 'traced':
                    self.assertIn('def process():', body)
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/'job'
            live.prepare(out, jobs)
            self.assertEqual((out/'boost72.sha256').read_bytes(), Path('jetson/boost72.sha256').read_bytes())
            self.assertFalse((out/'boost.sha256').exists())
            self.assertNotIn('callers.py', [x.name for x in out.iterdir()])

    def test_whole_answers(self):
        self.assertTrue(callers.grade(' [1, 2]\n', [1,2]))
        for text in ('[true, 2]', '[1,2.0]', '[1,2] ok', '[1]', 'answer: [1,2]', 'null'):
            self.assertFalse(callers.grade(text, [1,2]))
