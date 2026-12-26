import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from horizonkv.check import allocations, compare
from horizonkv.prepare import prepare, replace


class Checks(unittest.TestCase):
    def test_prove_paging_and_resident_indexer(self):
        def log(a, b):
            return "".join(f"llama_kv_cache: size =    {size} MiB (test)\n" for size in (a, b))

        allocations(log("8.00", "2.00"), False)
        allocations(log("0.00", "2.00"), True)
        for text in ("", log("8.00", "2.00"), log("0.00", "0.00")):
            with self.assertRaises(ValueError):
                allocations(text, True)

    def test_incomplete_or_bad_logits(self):
        control = [1.0] + [0.0] * 255
        for bad in ([], control[:-1], [float("nan")] * 256, control[::-1]):
            with self.assertRaises(ValueError):
                compare(control, bad, 1)

    def test_no_mutation_on_refusal(self):
        with TemporaryDirectory() as d:
            source = Path(d) / "source"
            (source / "src").mkdir(parents=True)
            first = source / "src/llama-kv-cache.cpp"
            first.write_text("different")
            for dest in (source, source / "nested", Path(d) / "new"):
                with self.assertRaises(ValueError):
                    prepare(source, dest)
            self.assertEqual(first.read_text(), "different")
            self.assertEqual(list(Path(d).iterdir()), [source])
            self.assertFalse((source / "nested").exists())

    def test_ambiguous_anchor(self):
        for text in ("", "input input"):
            with self.assertRaises(ValueError):
                replace(text, "input", "other")
