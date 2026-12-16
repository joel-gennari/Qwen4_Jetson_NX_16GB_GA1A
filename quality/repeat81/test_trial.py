"""Local tests with synthetic input and no network or browser."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from ga1a_worker import engine
from ga1a_worker.test_engine import Model
from quality.repeat81 import trial, replay


class Study(TestCase):
    def test_frozen(self):
        for line in Path(__file__).with_name("frozen.sha256").read_text().splitlines():
            digest, name = line.split()
            self.assertEqual(digest, sha256(Path(name).read_bytes()).hexdigest())

    def test_cases(self):
        self.assertEqual(set(trial.ORDER), set(trial.FAULTS))
        self.assertEqual(len(set(trial.seed(k) for k in trial.ORDER)), 9)
        self.assertNotIn(trial.CONTROL.read_text(), [trial.seed(k) for k in trial.ORDER])

    def test_budget_is_only_change(self):
        with TemporaryDirectory() as tmp, patch.object(replay, "verify") as verifier:
            verifier.return_value = [{"rule":"move", "detail":"Illegal move."}]
            parent = Path(tmp)
            baseline = replay.prepare(parent / "baseline", "chain_push", "wrong\n", 0)
            repeat = replay.prepare(parent / "repeat", "chain_push", "wrong\n", 512)
            self.assertEqual(baseline[2], repeat[2])
            for (queue, _, _), budget in ((baseline, 0), (repeat, 512)):
                model = Model("another")
                with patch.object(model, "prepare", wraps=model.prepare) as prepare:
                    engine.serve(queue, model, once=True, verifier=verifier)
                    self.assertEqual(prepare.call_args.kwargs["thinking"], budget)
                self.assertEqual((queue.root.parent / "game/rules.js").read_text(), "\n")

    def test_default_refuses_same_failure(self):
        with TemporaryDirectory() as tmp, patch.object(replay, "verify") as verifier:
            verifier.return_value = [{"rule":"move", "detail":"Illegal move."}]
            root = Path(tmp) / "copy"
            queue, key, _ = replay.prepare(root, "chain_push", "wrong\n", 0)
            engine.serve(queue, Model("changed"), once=True, verifier=verifier)
            self.assertTrue(replay.eligible(root))
            engine.serve(queue, Model(), once=True, verifier=verifier)
            self.assertEqual(engine.control(queue, key, "status")["stops"], {"rules":"repeated_check"})
