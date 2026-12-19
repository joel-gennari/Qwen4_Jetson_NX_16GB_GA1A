import tempfile
import unittest
from pathlib import Path

from jetson.ista143.bundle import build
from jetson.ista143.report import allocations
from jetson.ista143.screen import flags


class TestScreen(unittest.TestCase):
    def test_limit(self):
        for cache,k in [('q8_0',128),('f16',64),('q4_0',32)]:
            with self.assertRaises(ValueError):
                flags(cache,k)
        self.assertEqual(flags('q8_0',64)[:4],('-ctk','q8_0','-ctv','q8_0'))

    def test_both_buffers(self):
        logs = [f'llama_kv_cache: size = {n}.00 MiB ( 32768 cells,  10 layers, 1/1 seqs), K (q8_0): V (q8_0):'
                for n in [340,85]]
        self.assertEqual(allocations(logs,'q8_0',32),425)
        for lines in (logs[:1],logs+logs,[logs[0],logs[1].replace('q8_0','f16')]):
            with self.assertRaises(ValueError):
                allocations(lines,'q8_0',32)

    def test_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'trial'
            build(out)
            self.assertEqual({p.name for p in out.iterdir()},
                             {'traded.json','trial.py','probe.py','peer.py','run','screen.py'})
            with self.assertRaises(FileExistsError):
                build(out)


class TestAsk(unittest.TestCase):
    def owner(self, root):
        from unittest.mock import MagicMock
        owner = MagicMock()
        (root/'runs').mkdir()
        owner.s.ROOT = root
        owner.settings.return_value = (32768, ('--ctx-checkpoints','2'), 512, ('router',))
        return owner

    def test_busy(self):
        from jetson.ista143.ask import ask
        with tempfile.TemporaryDirectory() as tmp:
            owner = self.owner(Path(tmp))
            owner.stop_idle.side_effect = RuntimeError
            with self.assertRaises(RuntimeError):
                ask(owner, 'test')
            owner.start.assert_not_called()
            owner.s.running_ista.assert_not_called()

    def test_restore_even_on_input_rejection(self):
        from jetson.ista143.ask import ask
        with tempfile.TemporaryDirectory() as tmp:
            owner = self.owner(Path(tmp))
            model = owner.s.running_ista.return_value.__enter__.return_value
            import io
            model.http.return_value.__enter__.return_value = io.StringIO('{"input_tokens":64513}')
            owner.s.SwitchError = ValueError
            with self.assertRaises(ValueError):
                ask(owner, 'test')
            model.answer.assert_not_called()
            owner.start.assert_called_once()
            args = owner.s.running_ista.call_args.args
            self.assertEqual(owner.s.running_ista.call_args.kwargs["batch"], 256)
            self.assertEqual(args[2:], (65536, ('--ctx-checkpoints','2','-ctk','q8_0','-ctv','q8_0')))
            self.assertFalse(args[0].exists())

    def test_stdin_only(self):
        import io
        from unittest.mock import patch
        from jetson.ista143 import ask
        with patch('sys.stdin', io.StringIO('test secret')), patch('sys.stderr', io.StringIO()), \
                patch.object(ask.subprocess,'run') as run:
            run.return_value.returncode = 0
            with patch('sys.argv',['ask']):
                ask.main()
            self.assertEqual(run.call_args.kwargs['input'],'test secret')
            self.assertNotIn('test secret',str(run.call_args.args))


class TestEvidence(unittest.TestCase):
    def test_saved_results(self):
        import json
        from jetson.ista143.report import report, summarize
        root = Path(__file__).parents[2]/'results/2026-12-20/lab-143'
        data = json.loads((root/'screens.json').read_text())
        rows = list(report(data))
        self.assertEqual([(r['k'], r['batch']) for r in rows],
                         [(32,512),(32,512),(40,512),(48,512),(64,512),(64,256)])
        self.assertTrue(all(not r['lost'] and len(r['solves'])==5 for r in rows))
        self.assertEqual(rows[-1]['mib'],850)
        self.assertEqual(rows[-1]['min_mib'],1551)
        partial = json.loads((root/'interrupted.json').read_text())
        with self.assertRaises(ValueError):
            summarize(partial['rows'],partial['grades'],partial['buffers'])
        data[-1]['rows'][8]['cached'] = 0
        with self.assertRaises(ValueError):
            summarize(**data[-1])
