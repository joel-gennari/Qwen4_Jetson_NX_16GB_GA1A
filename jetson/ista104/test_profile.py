from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from jetson.ista104 import bundle, link, observe, report

GATES = {"IQ2_XS": 5, "IQ3_S": 2}
GEOMETRY = {"gate100": dict(spec=[4, 6, 2, 1, 0, 4], dims=[16, 40, 1, 32, 4, 1]),
            "gate102": dict(spec=[4, 6, 2, 1, 0, 1], dims=[64, 40, 1, 32, 4, 1])}
TAGS = b"ISTA_DOWN98 iq3s mode=7\nISTA_GATE IQ2_XS mode=5\nISTA_GATE IQ3_S mode=2\n"
Q8 = b"ISTA_DENSE104 8 256 8192 5 8 16 8192 1 1 1 1 1 4096 1 1 32 2 1\n"
IQ4 = b"ISTA_DENSE104 23 2048 12288 5 8 64 12288 1 1 1 1 1 6144 1 1 32 2 1\n"


class Observe(unittest.TestCase):
    def test_bundle(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"lab"
            bundle.build(out, "ista103", "a"*64, "b"*64, GATES)
            script = (out/"run").read_text()
            subprocess.run(["bash", "-n", out/"run"], check=True)
            for file in out.glob("*.py"):
                compile(file.read_text(), file.name, "exec")
            for line in (out/"inputs.sha256").read_text().splitlines():
                digest, name = line.split()
                self.assertEqual(sha256((out/name).read_bytes()).hexdigest(), digest)
            self.assertEqual(script.count("\narm "), 1)
            self.assertEqual(script.count("\nowner_idle\n"), 2)
            self.assertLess(script.index("\nowner_idle\n"), script.index('"$d/verify.py"'))
            self.assertLess(script.index("flock -n 9"),script.rindex("\nowner_idle\n"))
            self.assertLess(script.rindex("\nowner_idle\n"),script.index("trap restore EXIT"))
            self.assertEqual(script.count("tune/monitor.py"), 3)
            self.assertLess(script.index("./qwen4 stop"), script.index('python3 -B "$d/link.py"'))
            for key in ("trap restore EXIT", "start 9>&-", "flock -n 9", "ga1a_os.smoke",
                        "control_check", "router/r88", "nsys --version", "ista103/full"):
                self.assertIn(key, script)
            self.assertIn("GPU = HERE/'full'", (out/"trial.py").read_text())
            self.assertIn("observe.collect(content)", (out/"capture.py").read_text())
            self.assertEqual(len(json.loads((out/"tasks.json").read_text())["blocks"][0]), 1)
        for invalid in ("../ista99", "ista99;echo", "boost72"):
            with self.assertRaises(ValueError):
                link.config(invalid, "a"*64, "b"*64, GATES)
        with self.assertRaises(ValueError):
            link.config("ista99", "a"*64, "b"*64, {"other": 3})

    def test_pins_and_variants(self):
        source = r"""
        ISTA_GATE IQ3_S mode=2\n
        gate102<4,6,2,1,0,1><<<dim3(64,40),dim3(32,4),0,stream>>>
        ISTA_GATE IQ2_XS mode=5\n
        gate100<4,6,2,1,0,4><<<dim3(16,40),dim3(32,4),0,stream>>>
        """
        self.assertEqual(link.launch_geometry(source, GATES), GEOMETRY)
        for gates in ({}, {"IQ2_XS": 5}, dict(GATES, IQ3_S=4)):
            with self.assertRaises(ValueError):
                link.launch_geometry(source, gates)
        with self.assertRaises(ValueError):
            link.dispatch("wrong source")

    @unittest.skipUnless(shutil.which("c++"), "No local C++ compiler")
    def test_host_capture(self):
        code = """
#include <array>
#include <cstdio>
#include <mutex>
#include <utility>
enum kind {GGML_TYPE_Q8_0=8, GGML_TYPE_IQ4_XS=23};
struct xyz {unsigned x,y,z;};
template<kind type> void sample(int ncols_x) {
    const bool ids = false;
    int nrows_x=8192, c_ncols_dst=5, stride_row_x=8, stride_col_y=16, stride_col_dst=8192;
    int nchannels_x=1, nchannels_y=1, nchannels_dst=1, nsamples_x=1, nsamples_dst=1;
    std::pair<xyz,xyz> dims = {{4096,1,1},{32,2,1}};
""" + (bundle.HERE/"counter.inc").read_text() + """
}
int main() {
    for (int i=0; i<200; ++i) sample<GGML_TYPE_Q8_0>(256);
    for (int i=1; i<=100; ++i) sample<GGML_TYPE_Q8_0>(i);
}
"""
        with TemporaryDirectory() as tmp:
            exe = Path(tmp)/"counter"
            subprocess.run(["c++", "-std=c++17", "-x", "c++", "-", "-o", exe], input=code,
                           text=True, check=True)
            raw = subprocess.run([exe], check=True, capture_output=True).stderr
            self.assertTrue(raw.startswith(Q8))
            self.assertEqual(len(raw.splitlines()), 17)
            self.assertTrue(raw.endswith(b"ISTA_DENSE104 overflow\n"))

    def test_reject_invalid_shape_and_dispatch(self):
        for extra in (b"ISTA_DENSE104 overflow\n", Q8, Q8.replace(b" 16 ", b" 1 ")):
            with self.assertRaises(ValueError):
                observe.parse(TAGS+Q8+IQ4+extra, GATES)
        with self.assertRaises(ValueError):
            observe.parse(TAGS+Q8+IQ4, {})

    def test_do_not_guess_on_geometry_collision(self):
        shapes = observe.parse(TAGS+Q8+IQ4, GATES)["shapes"]
        shapes.append(dict(shapes[0], activation_stride=32))
        calls = Counter({(8, 4096, 1, 1, 32, 2, 1): 20, (23, 6144, 1, 1, 32, 2, 1): 4})
        result = report.match_dense(shapes, calls, calls, 2)
        self.assertEqual([r["match"] for r in result], ["ambiguous", "unique"])
        with self.assertRaises(ValueError):
            report.match_dense(shapes[:1], calls, calls, 2)


class Timeline(unittest.TestCase):
    def test_visible_and_missing_nodes(self):
        rows = []

        def add(name, dims=(1, 1, 1, 32, 1, 1), symbol=""):
            t = len(rows)*10000
            rows.append(report.legacy.Kernel(t, t+8000, name, symbol, *dims))

        with (report.ROOT/"ista/layers.csv").open() as stream:
            layers = [r for r in csv.DictReader(stream) if r["role"] == "decoder"]
        for _ in range(2):
            add("top_k_radix_init")
            for kind, gx in ((8, 4096), (23, 6144)):
                add("mul_mat_vec_q", (gx, 1, 1, 32, 2, 1),
                    f"void mul_mat_vec_q<(ggml_type){kind}, (int)5, (bool)0, (bool)0, (bool)0>")
            for layer in layers:
                add("topk_moe_cuda")
                if layer["gate"] in link.GATES:
                    name = link.GATES[layer["gate"]]
                    spec = ", ".join(f"(int){v}" for v in GEOMETRY[name]["spec"])
                    add(name, GEOMETRY[name]["dims"], f"void {name}<{spec}>")
                elif layer["gate"] in ("IQ1_M", "IQ2_XXS"):
                    add("iq1_gate" if layer["gate"] == "IQ1_M" else "grouped15", (64, 8, 5, 32, 4, 1))
                else:
                    fmt = {"IQ1_S": 19, "IQ2_S": 22}[layer["gate"]]
                    add("mul_mat_vec_q_moe", (256, 8, 1, 32, 5, 1),
                        f"void mul_mat_vec_q_moe<(ggml_type){fmt}, (int)2, (bool)1, (bool)0>")
                fmt = {"IQ2_XXS": 16, "IQ2_XS": 17, "IQ2_S": 22, "IQ3_XXS": 18, "IQ3_S": 21}[layer["down"]]
                if fmt == 18:
                    add("mul_mat_vec_q_moe", (1024, 8, 1, 32, 5, 1),
                        "void mul_mat_vec_q_moe<(ggml_type)18, (int)2, (bool)0, (bool)0>")
                else:
                    name = "down98" if fmt == 21 else "down71"
                    dims = (16, 40, 1, 32, 8, 1) if fmt == 16 else (32, 40, 1, 32, 4, 1)
                    add(name, dims, f"void {name}<(ggml_type){fmt}, (int)4>")
                add("moe_weighted_reduction_f32")
            add("mul_mat_q_few", (15520, 1, 1, 32, 4, 1))
        add("top_k_radix_init")
        shapes = observe.parse(TAGS+Q8+IQ4, GATES)["shapes"]
        complete = report.phases(rows, shapes, GEOMETRY)
        self.assertEqual(complete["passes"], 2)
        self.assertEqual(len(complete["experts"]), 11)
        self.assertEqual(complete["missing_by_layer"], {})
        template = rows[3:164]
        del rows[5]
        partial = report.phases(rows, shapes, GEOMETRY)
        self.assertEqual(partial["missing_by_layer"], {"0 down": 1})
        key = "router_to_reduction"
        self.assertEqual(complete["ms_per_pass"][key], partial["ms_per_pass"][key])
        with self.assertRaises(ValueError):
            report.phases(rows, shapes, dict(GEOMETRY, gate102=dict(dims=[], spec=[])))

        # Secondary analysis requires all dense launches in every interval.
        # Drop a single reduction in each and leave the primary scorer strict.
        evidence = report.ROOT/"results/2026-12-17/lab-104/trace/dense.json"
        inventory = json.loads(evidence.read_text())["dense"]
        shapes = [r["host_shapes"][0] for r in inventory]
        rows.clear()
        # Rebuild the synthetic timeline using the original layer pair order.
        for _ in range(2):
            add("top_k_radix_init")
            for record, shape in zip(inventory, shapes):
                for i in range(int(record["calls_per_pass"])):
                    add("mul_mat_vec_q", (*record["grid"], *record["block"]),
                        f"void mul_mat_vec_q<(ggml_type){shape['type']}, (int)5, (bool)0, (bool)0, (bool)0>")
            for i, r in enumerate(template):
                if i != 3:
                    add(r.name, r[4:], r.symbol)
        add("top_k_radix_init")
        with self.assertRaises(ValueError):
            report.phases(rows, shapes, GEOMETRY)
        result = report.dense_only(rows, shapes, GEOMETRY)
        self.assertEqual(result["missing_reductions"], {"0": 2})
        self.assertEqual(result["dense"][0]["recorded_calls"], 160)
        del rows[1]
        with self.assertRaisesRegex(ValueError, "Incomplete dense"):
            report.dense_only(rows, shapes, GEOMETRY)
