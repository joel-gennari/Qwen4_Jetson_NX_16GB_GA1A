from pathlib import Path
import subprocess
import tempfile
import unittest

from jetson.ista97 import bundle, verify


class Profile(unittest.TestCase):
    def test_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/"run97"
            bundle.build(out)
            subprocess.run(["bash", "-n", str(out/"run")], check=True)
            script = (out/"run").read_text()
            self.assertIn('trap restore EXIT', script)
            self.assertIn('flock -n 9', script)
            self.assertIn('start 9>&-', script)
            self.assertIn('python3 -B tune/monitor.py "$out/$index.csv" python3 -B "$d/capture.py"', script)
            self.assertTrue(script.endswith('arm 0 control 4 0\narm 1 tuned 4 0\n'))
            verify.verify(out, out/"inputs.sha256")
            (out/"capture.py").write_text("tampered")
            with self.assertRaises(ValueError):
                verify.verify(out, out/"inputs.sha256")

    def test_fail_closed(self):
        for text in ["", "twice twice"]:
            with self.assertRaises(ValueError):
                bundle.replace(text, "twice", "")


class Timeline(unittest.TestCase):
    def test_generic_is_disambiguated_by_template_and_launch(self):
        from jetson.ista97.report import Kernel, expert
        symbol = "void mul_mat_vec_q_moe<(ggml_type)21, (int)2, (bool)0, (bool)0>"
        down = Kernel(0, 10, "mul_mat_vec_q_moe", symbol, 1024, 8, 1, 32, 5, 1)
        self.assertEqual(expert(down), ("down", "IQ3_S"))
        gate = down._replace(gx=256, symbol=symbol.replace("(bool)0", "(bool)1", 1))
        self.assertEqual(expert(gate), ("gate_up", "IQ3_S"))
        for bad in (down._replace(gx=256), gate._replace(gy=9), down._replace(by=4)):
            with self.assertRaises(ValueError):
                expert(bad)

    @staticmethod
    def fixture():
        from jetson.ista97.report import Kernel
        rows = []

        def add(name, gx=1, gy=1, gz=1, by=4, symbol=""):
            t = len(rows)*10000
            rows.append(Kernel(t, t+8000, name, symbol, gx, gy, gz, 32, by, 1))

        add("discard")
        for _ in range(2):
            add("top_k_radix_init")
            for layer in range(40):
                add("topk_moe_cuda")
                add("grouped15" if layer < 32 else "iq1_gate", 64, 8, 5)
                typ = 16 if layer < 8 else 17 if layer < 32 else 22
                add("down71", 16 if typ == 16 else 32, 40,
                    by=8 if typ == 16 else 4, symbol=f"void down71<(ggml_type){typ},")
                add("moe_weighted_reduction_f32")
            add("stripe2048", 15520)
        add("top_k_radix_init")
        add("discard")
        return rows

    def test_boundaries_and_missing_node(self):
        from jetson.ista97.report import phases
        rows = self.fixture()
        expected = phases(rows, "control")
        self.assertEqual(expected["passes"], 2)
        self.assertEqual(expected["discarded_edge_nodes"], 3)
        del rows[4]
        actual = phases(rows, "control")
        self.assertEqual(actual["missing_calls_by_layer"], {"0 down": 1})
        for key in ("pass", "router_to_reduction"):
            self.assertEqual(actual["ms_per_pass"][key], expected["ms_per_pass"][key])
        self.assertLess(actual["ms_per_pass"]["down"], expected["ms_per_pass"]["down"])

    def test_reject_partial_or_overlapping_intervals(self):
        from jetson.ista97.report import phases
        rows = self.fixture()
        for bad in (rows[:5], rows[:2]+rows[3:], [rows[0]]+rows):
            with self.assertRaises(ValueError):
                phases(bad, "control")
