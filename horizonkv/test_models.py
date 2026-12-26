import unittest

from horizonkv.models import validate


class Measurements(unittest.TestCase):
    def test_real_layers_required(self):
        allocations = ("llama_kv_cache: size = 0.02 MiB\nllama_kv_cache: size = 40.00 MiB\n"
                       "sched_reserve: CUDA0 compute buffer size =    37.13 MiB\n")
        row = "HKV cells=2310 reads=480 pages=480\n"
        log = allocations + row * 10
        self.assertEqual(validate(log, "shared", 2310), 4800)
        for bad in (log+row, allocations, log.replace("CUDA0", "CPU"),
                    log.replace("2310", "2304", 1), log.replace("reads=480", "reads=0", 1),
                    log.replace("pages=480", "pages=513"), log.replace("0.02", "160.00")):
            with self.assertRaises(ValueError):
                validate(bad, "shared", 2310)
        control = allocations.replace("0.02", "160.00")
        self.assertEqual(validate(control, "control", 2310), 0)
        with self.assertRaises(ValueError):
            validate(control+row, "control", 2310)


class Report(unittest.TestCase):
    def test_complete_and_guarded(self):
        import json
        from horizonkv.report import CASES, extract, summary
        lines = []
        for model, mode, batch in CASES:
            row = dict(prefill_s=1, decode_s=2 if mode != "control" else 1,
                       exact=True, tokens=6, reads=int(mode != "control"), min_mib=1250, max_c=45)
            lines.append(f"{model} {mode} {batch} " + json.dumps(row))
        lines.append("passed qualify")
        self.assertEqual([r[-1] for r in summary(extract(lines))], ["hold", "hold"])
        for invalid in (lines[:-1], lines[1:], lines[:1]+lines,
                        [line.replace("1250", "1199") for line in lines]):
            with self.assertRaises(ValueError):
                extract(invalid)


class Stress(unittest.TestCase):
    def test_prediction_alignment(self):
        from horizonkv.models import compare
        base = {"predictions": list(range(96)), "decode_s": 2}
        paged = {"predictions": list(range(95)) + [200], "decode_s": 3}
        self.assertEqual(compare(base, paged), (1.5, 95))
        with self.assertRaises(ValueError):
            compare(base, dict(paged, predictions=paged["predictions"][:-1]))


class StressReport(unittest.TestCase):
    def test_reverse_order_and_early_stop(self):
        import json
        from horizonkv.report import stress_summary
        lines = []
        for model in ("qwen4", "ista"):
            for i in range(3):
                for mode in (("shared", "control") if i == 1 else ("control", "shared")):
                    row = dict(prefill_s=1, decode_s=1, tokens=96, min_mib=2400, max_c=45,
                               reads=int(mode == "shared"))
                    lines.append(f"{model} {mode} 128 " + json.dumps(row))
                matches = 95 if model == "qwen4" else 89
                lines.append(f"{model} pair {i} decode_ratio 1.0 matches {matches}")
                if matches == 89:
                    lines.append("stop early ista")
                    break
        lines.append("passed stress")
        data = stress_summary(lines)
        self.assertEqual(data["qwen4"]["matches"], 285)
        self.assertEqual(data["ista"]["steps"], 96)
        for bad in (lines[:-1], lines[:3]+lines[4:], lines[:-2]+lines[-1:]):
            with self.assertRaises(ValueError):
                stress_summary(bad)
