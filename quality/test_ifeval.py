"""Exercise offline preparation and export without public prompts or inference."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quality import ifeval
from quality.design48.bench import digest


class IFEval(unittest.TestCase):
    def test_unexpected_source(self):
        with self.assertRaises(ValueError):
            ifeval.jobs(Path(__file__))

    def test_private_batches(self):
        tasks = [dict(id=i, requests=[['full', 'Prompt '+str(i), 1536]]) for i in range(17)]
        with TemporaryDirectory() as directory:
            root = Path(directory)/'trial'
            ifeval.prepare(root, tasks)
            self.assertEqual(len(list(root.glob('batch-*'))), 2)
            for folder, items in ifeval.batches(root, tasks):
                self.assertEqual(json.loads((folder/'jobs.json').read_text()), items)
                (folder/'exit').write_text('0')
                (folder/'guard.csv').write_text('max_C,available_MiB\n43,2300\n')
                with (folder/'rows.jsonl').open('w') as log, (folder/'answers.private').open('w') as out:
                    for item in items:
                        arm, text, budget = item['requests'][0]
                        answer = '  Example\n'+text
                        row = dict(id=item['id'], arm=arm, budget=budget, thought=True,
                                   prompt_sha256=digest(text), answer_sha256=digest(answer),
                                   finish='stop' if item['id'] else 'length', route='coding', cache_n=0)
                        print(json.dumps(row), file=log)
                        print(json.dumps(answer), file=out)
            output = root/'responses.jsonl'
            last = root/'batch-01'/'answers.private'
            saved = last.read_text()
            last.write_text('')
            with self.assertRaises(ValueError):
                ifeval.export(root, tasks)
            self.assertFalse(output.exists())
            last.write_text(saved)
            self.assertEqual(ifeval.export(root, tasks), dict(responses=17, cutoffs=1))
            pairs = [json.loads(line) for line in output.read_text().splitlines()]
            self.assertEqual(pairs[-1], dict(prompt='Prompt 16', response='  Example\nPrompt 16'))
            with self.assertRaises(FileExistsError):
                ifeval.export(root, tasks)
