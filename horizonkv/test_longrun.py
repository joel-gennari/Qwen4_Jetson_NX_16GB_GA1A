import unittest

from horizonkv.longrun import LENGTH, validate


class HybridEvidence(unittest.TestCase):
    def setUp(self):
        self.end = LENGTH + 96 + 6
        self.cache = ("llama_kv_cache: size = 1020.00 MiB\n"
                      "llama_kv_cache: size = 340.00 MiB\n"
                      "CUDA0 compute buffer size = 512.00 MiB\n")
        self.row = f"Hybrid end={self.end} reads=11 peak=44\n"

    def test_layers_and_control(self):
        self.assertEqual(validate(self.cache + self.row*10, True, self.end), (110, 44))
        control = self.cache.replace("1020", "1360")
        self.assertEqual(validate(control, False, self.end), (0, 0))
        with self.assertRaises(ValueError):
            validate(control + self.row, False, self.end)

    def test_reject_partial_or_resident_run(self):
        base = self.cache + self.row*9
        for last in ["", self.row*2, self.row.replace("11 ", "0 "),
                     self.row.replace("44", "32772"), self.row.replace(str(self.end), "65536")]:
            with self.assertRaises(ValueError):
                validate(base + last, True, self.end)
        for bad in ["340.00", "1020.00", "CUDA0"]:
            with self.assertRaises(ValueError):
                validate((base + self.row).replace(bad, ""), True, self.end)


class MatchedResults(unittest.TestCase):
    def test_order_restoration_and_measurement(self):
        from horizonkv.summary128 import ORDER, extract, summary
        lines = []
        for model, mode in ORDER:
            counts = "(10, 4)" if mode == "hybrid" else "(0, 0)"
            lines.extend([f'{model} {mode} '+ '{"forced_s": 8, "prefill_s": 800, "decode_s": 0.5, '
                          '"tokens": 6, "exact": true, "wall_s": 820, "min_mib": 1400, "max_c": 50}',
                          f"reads and peak {counts}", f"passed {model}-{mode}"])
        self.assertEqual([r["steps"] for r in summary(extract(lines))], [12]*4)
        for changed in [lines[:-1], lines[3:]+lines[:3], lines+["extra"],
                        [lines[0].replace("true","false")]+lines[1:],
                        [lines[0].replace("1400","1100")]+lines[1:],
                        [lines[0].replace("800","NaN")]+lines[1:],
                        [lines[0],"reads and peak (0, 0)"]+lines[2:]]:
            with self.assertRaises(ValueError):
                extract(changed)
