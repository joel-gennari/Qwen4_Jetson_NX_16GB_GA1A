"""Offline bank, comparison and installation checks."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from jetson.ista144 import bank, bundle, report
from tools import switch_ista


class Study(unittest.TestCase):
    def test_examples_and_checks(self):
        examples = {'alarms':([5,8,1,6],2), 'reagents':([5,8],3), 'ballots':([5,7,7,1],19)}
        for name,(case,job,checks) in bank.bank().items():
            rows,setting = case.example
            intermediate,expected = examples[name]
            self.assertEqual(case.first.fn(rows),intermediate)
            self.assertEqual(case.second.fn(intermediate,setting),expected)
            self.assertEqual(checks[-1][0],([rows,setting],expected))
            self.assertTrue(all(len(group)>400 for group in checks))
            self.assertEqual(len(job['targets']),2)

    def test_frozen_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'stage'
            bundle.build(target)
            blocks = json.loads((target/'jobs.json').read_text())
            self.assertEqual([len(b) for b in blocks],[8,8,7])
            self.assertEqual(len({r['name'] for b in blocks for r in b}),23)
            for block in blocks:
                self.assertEqual([r['budget'] for r in block],[512]*(len(block)-1)+[4096])
                for row in block:
                    self.assertEqual(set(row),{'name','prompt','budget'})
            with self.assertRaises(FileExistsError):
                bundle.build(target)

    def test_switch_only_pinned_private_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            version = root/'r144'
            version.mkdir(mode=0o700)
            (root/'r145').symlink_to(version)
            with patch.object(switch_ista.subprocess,'run') as call:
                for name in ('../r144','current','r145'):
                    with self.assertRaises(ValueError):
                        switch_ista.release(root,name)
                call.assert_not_called()
                self.assertEqual(switch_ista.release(root,'r144'),version)
                call.assert_called_once()

    def test_matched_receipts(self):
        data = json.loads((report.ROOT/'comparison.json').read_text())
        results = report.report(**data)
        self.assertEqual(results['32']['short']['missed'], ['highlight'])
        self.assertEqual(results['64']['short']['missed'], ['standings','highlight'])
        for arm in results.values():
            self.assertEqual(arm['pairs']['solved'],3)
            self.assertEqual(arm['total']['cutoffs'],0)
        data['rows'][1]['cached'] = 1
        with self.assertRaises(ValueError):
            report.report(**data)

    def test_larger_peer_fixture(self):
        from jetson.ista144 import long_pair
        self.assertEqual(long_pair.frozen(),json.loads(Path(long_pair.__file__).with_name('long.json').read_text()))
        case,_,checks = long_pair.record()
        self.assertEqual(case.first.fn(case.example[0]),[1,3])
        self.assertEqual(checks[2][0][1],2)
