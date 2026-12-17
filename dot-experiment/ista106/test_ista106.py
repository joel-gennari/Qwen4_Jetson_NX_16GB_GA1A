from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import bundle
import check
import report


class Dense106(unittest.TestCase):
    def test_manifest_and_control(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"lab"
            bundle.bundle(out)
            subprocess.run(["bash", "-n", out/"run"], check=True)
            run = (out/"run").read_text()
            self.assertEqual(run.count("tune/monitor.py"), 2)
            self.assertEqual(run.count("ga1a_os.smoke"), 2)
            for marker in ("flock -n 9", "trap restore EXIT", "start 9>&-", "router/r88", "idle"):
                self.assertIn(marker, run)
            records = (out/"inputs.sha256").read_text().splitlines()
            for row in records:
                digest, name = row.split()
                self.assertEqual(sha256((out/name).read_bytes()).hexdigest(), digest)
            self.assertEqual(len(records), len(list(out.iterdir()))-1)
            self.assertEqual((out/"tile.cuh").read_bytes(), (bundle.HERE/"dense106.cuh").read_bytes())
            source = (out/"fixture.inc").read_text()
            self.assertEqual(source.count("dense106<"), len(bundle.MODES))
            for item in ("mul_mat_vec_q<GGML_TYPE_Q8_0,5,false,false,false>",
                         "dim3(4096,1,1),dim3(32,2,1)", "make_uint3(1,0,1)",
                         "106041 : 106017", "trial106(pass,1,8,16,8192)",
                         "std::isfinite", "std::memcmp", "0xffffffffu", "cudaGraphLaunch"):
                self.assertIn(item, source)
            self.assertNotIn("@", source)
            self.assertNotIn("mul_mat_vec_q_moe", source)
            self.assertEqual(check.observed()["k"], 256)

    def test_output_and_lane_coverage(self):
        self.assertEqual(len(set(bundle.MODES)), len(bundle.MODES))
        for warps, minimum, tile, _, _ in bundle.MODES:
            self.assertLessEqual(warps*minimum*32, 1536)
            self.assertEqual([((b*warps+w)*tile+i) for b in range(8192//(tile*warps))
                              for w in range(warps) for i in range(tile)], list(range(8192)))
        self.assertEqual([(lane//4)*32+(lane%4)*8+i for lane in range(32) for i in range(8)], list(range(256)))

    @unittest.skipUnless(shutil.which("c++"), "No host C++ compiler")
    def test_scalar_reference(self):
        code = (bundle.HERE/"host.cpp").read_text()+"\nint main() {\n"
        for mode in bundle.MODES:
            spec = ",".join(map(str, mode))
            for layout in ("8,8,8192", "8,16,8192", "10,19,8203"):
                code += f"    test<{spec}>({layout});\n"
        with TemporaryDirectory() as tmp:
            exe = Path(tmp)/"host"
            subprocess.run(["c++", "-std=c++17", "-fno-strict-aliasing", "-x", "c++", "-",
                            "-I", str(bundle.HERE), "-o", exe], input=code+"}\n", text=True, check=True)
            subprocess.run([exe], check=True)

    def test_qualification(self):
        lines = []
        for seed in range(2):
            for layout, guards in enumerate((6144,6144,16704)):
                lines.append(f"parity {seed} {layout} 7208960 {guards} 5280")
                if layout == 1:
                    for r in range(24):
                        line = [100, 90, 85]+[101]*9
                        lines.append(f"timing {seed} {r} "+" ".join(map(str, line)))
        raw = "\n".join(lines+["complete"])
        times = report.score(raw)
        self.assertEqual(report.select(times), 2)
        times[1][2] = 91
        self.assertEqual(report.select(times), 0)
        for bad in (raw.replace("5280", "5279", 1), raw.replace("16704", "16703", 1),
                    raw.replace("7208960", "0", 1), raw.replace("timing 0 1 ", "timing 0 0 "),
                    raw.replace("complete", ""), raw+"\nextra"):
            with self.assertRaises(ValueError):
                report.score(bad)
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            csv = "available_MiB,max_C\n1400,43\n"
            for name in ("build", "probe"):
                (out/f"{name}.csv").write_text(csv)
            (out/"probe.txt").write_text(raw)
            (out/"exit").write_text("0")
            result = report.report(out)
            self.assertEqual(result["comparisons"], 43253760)
            self.assertEqual(result["guard_cells"], 57984)
            self.assertEqual(result["zero_cases"], 31680)
            (out/"probe.csv").write_text(csv+"1199,43\n")
            with self.assertRaises(ValueError):
                report.report(out)
