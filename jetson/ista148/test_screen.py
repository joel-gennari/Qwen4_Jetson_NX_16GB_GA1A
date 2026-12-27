from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from ga1a_os.ista_session import ISTA_PROFILES
from jetson.ista147 import screen as previous
from jetson.ista148 import screen
from jetson.ista148.report import report, ROOT


class Full(unittest.TestCase):
    def test_placement(self):
        opts = ISTA_PROFILES['ista64'][1]
        for profile in ('128','192','256','288'):
            batch,flags = screen.settings(profile,opts,previous)
            self.assertEqual(batch,int(profile))
            self.assertEqual(flags,previous.flags(opts,128,True))
            self.assertIn('(32|36|33|38|39)',flags[1])
        with self.assertRaises(ValueError):
            screen.settings('320',opts,previous)

    def test_restore_after_failure(self):
        actions = []

        @contextmanager
        def lock(path):
            actions.append('hold '+path.name)
            try:
                yield
            finally:
                actions.append('release '+path.name)

        with TemporaryDirectory() as name, patch.object(screen,'HERE',Path(name)):
            root = Path(name)
            (root/'jobs.json').write_text('[[],[],[]]')
            (root/'profile').write_text('256')
            (root/'runs').mkdir()
            s = SimpleNamespace(ROOT=root,verify_files=Mock())
            r = SimpleNamespace(s=s,engine=None,h=SimpleNamespace(STATE=root,check_board=Mock()),
                                SWITCH='switch',lock=lock,stop_idle=lambda:actions.append('idle'),
                                start=lambda:actions.append('restore'),attach=Mock(),
                                environment_clear=Mock(side_effect=RuntimeError('occupied')))
            with self.assertRaisesRegex(RuntimeError,'occupied'):
                screen.run(r,Mock(),None,None,None)
            self.assertEqual(actions,['hold switch','idle','hold lock','release lock','restore','release switch'])
            r.stop_idle = Mock(side_effect=RuntimeError('busy'))
            with self.assertRaisesRegex(RuntimeError,'busy'):
                screen.run(r,Mock(),None,None,None)
            self.assertEqual(actions.count('restore'),1)

    def test_evidence(self):
        for profile in ('256','288'):
            data = json.loads((ROOT/f'{profile}.json').read_text())
            result = report(**data)
            self.assertEqual(result['total']['solved'],23)
            self.assertEqual([r[1] for r in result['recall']],[True]*3)
        for field,value in [('min_mib',1299),('graph_hits',0),('four_rows',False),
                            ('cached',1),('restored',False),('tokens',0),('exact',False)]:
            bad = json.loads((ROOT/'256.json').read_text())
            row = next(r for r in reversed(bad['rows']) if field in r)
            row[field] = value
            with self.assertRaises(ValueError):
                report(**bad)

    def test_stopped_screens(self):
        from jetson.ista148.paired import check
        for name in ('guard','guard-one','guard-192','guard-128'):
            evidence = json.loads((ROOT/f'{name}.json').read_text())
            metrics = check(**evidence)
            self.assertLess(metrics[-1]['min_mib'],1300)
            self.assertTrue(all(m['identical'] for m in metrics))
            evidence['status'] = 0
            with self.assertRaises(ValueError):
                check(**evidence)

    def test_coding_pairs(self):
        from jetson.ista148.paired import coding
        data = json.loads((ROOT/'coding.json').read_text())
        rates = coding(**data)
        self.assertEqual(rates[256]['generated'],rates[288]['generated'])
        for key,value in [('sha256','changed'),('batch',288),('cached',1),('checkpoints',1)]:
            bad = json.loads((ROOT/'coding.json').read_text())
            bad['rows'][0][key] = value
            with self.assertRaises(ValueError):
                coding(**bad)
