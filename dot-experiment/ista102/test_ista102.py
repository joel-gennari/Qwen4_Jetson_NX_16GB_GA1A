from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import bundle
import check
import report


class IQ3Gate(unittest.TestCase):
    def test_generation_and_split(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"probe"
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
            decoder = (out/"decode98.cuh").read_text()
            self.assertTrue(bundle.tile().startswith(decoder))
            kernel = (out/"gate102.cuh").read_text()
            self.assertNotIn("#include", kernel)
            self.assertNotIn("IQ2_XS", kernel)
            self.assertEqual(kernel.count("decode98<GGML_TYPE_IQ3_S,pair,local>"), 2)
            self.assertIn("table[k] = iq3s_grid[k]", kernel)
            self.assertIn("write14(first,u,g)", kernel)
            self.assertIn("write14(second,v,h)", kernel)
            self.assertIn("'gate102.cuh'", (out/"build.py").read_text())
            fixture = (out/"fixture.inc").read_text()
            self.assertEqual(fixture.count("gate102<"), len(bundle.MODES))
            for marker in ("weights(2*bank)", "fusion.gate = x + bank", "GGML_GLU_OP_SWIGLU",
                           "mul_mat_vec_q_moe<type,2,true>", "make_uint3(1,0,1)",
                           "plan14<<<1,64", "102041 : 102017", "rows=512, cols=2048",
                           "std::isfinite", "std::memcmp", "unique < 24 ? 9 : 8",
                           'trial<GGML_TYPE_IQ3_S,block_iq3_s>("iq3s_glu"'):
                self.assertIn(marker, fixture)

    def test_signed_bytes_and_codes(self):
        self.assertEqual(check.check_grid([0x0f030501]*512), 8192)
        for bad in ([0]*512, [0x01010100]*512, [0x01010101]*511):
            with self.assertRaises(ValueError):
                check.check_grid(bad)
        for qh in range(256):
            for i in range(8):
                self.assertEqual((qh << (8-i)) & 256, ((qh >> i) & 1) << 8)
        for q in range(8):
            iqs = 2*q
            self.assertEqual((iqs//4, (iqs << 1) & 4), (q//2, 4*(q & 1)))

    @unittest.skipUnless(shutil.which("c++"), "No C++ compiler")
    def test_instantiation(self):
        # Host-only C++ template check. Real PTX, numerical and graph validation
        # remain the responsibility of the guarded SM87 run.
        code = """
#include <cstdint>
#define __device__
#define __global__
#define __shared__
#define __forceinline__ inline
#define __launch_bounds__(a,b)
struct dim {unsigned x,y;} threadIdx, blockIdx;
struct int2 {int x,y;};
struct float2 {float x,y;};
struct block_iq3_s {uint16_t d; unsigned char qs[64],qh[8],signs[32],scales[4];};
struct block_q8_1 {int ds; signed char qs[32];};
enum ggml_type {GGML_TYPE_IQ3_S};
constexpr int QK_K=256,QK8_1=32;
uint32_t iq3s_grid[512];
int get_int_b2(const unsigned char*,int);
int get_int_b4(const signed char*,int);
int ggml_cuda_dp4a(int,int,int);
float __half2float(uint16_t);
float __low2float(int);
float2 make_float2(float,float);
void write14(float*,float*,float*);
void ggml_cuda_pdl_sync();
void ggml_cuda_pdl_lc();
void __syncthreads();
// Clang's host asm-operand-width check assumes AArch64 rather than PTX.
#if defined(__clang__) && defined(__aarch64__)
#pragma clang diagnostic ignored "-Wasm-operand-widths"
#endif
#include "tile.cuh"
"""
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"probe"
            bundle.bundle(out)
            for mode in bundle.MODES:
                name = ",".join(map(str, mode))
                code += (f"template void gate102<{name}>(const void*, const void*, "
                         "const block_q8_1*, const int2*, float*, int);\n")
            subprocess.run(["c++", "-std=c++17", "-x", "c++", "-fsyntax-only", "-"],
                           cwd=out, input=code, text=True, check=True)

    def test_measurements(self):
        lines = []
        for seed in range(2):
            for ids in (0, 8, 24, 40):
                lines.append(f"parity iq3s_glu {seed} {ids} 225280")
                if ids >= 24:
                    for r in range(24):
                        row = [100, 80, 75]+[100]*(len(bundle.MODES)-2)
                        lines.append(f"timing iq3s_glu {seed} {ids} {r} "+" ".join(map(str, row)))
        raw = "\n".join(lines+["complete"])
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            csv = "available_MiB,max_C\n1200,72\n"
            for name in ("build", "probe"):
                (out/f"{name}.csv").write_text(csv)
            (out/"exit").write_text("0\n")
            (out/"probe.txt").write_text(raw)
            record = report.report(out)
            self.assertEqual((record["comparisons"], record["mode"]), (1802240, 2))
            (out/"probe.csv").write_text(csv+"1199,70\n")
            with self.assertRaises(ValueError):
                report.report(out)
        times = report.score(raw)
        times[1, 40][2] = 101
        self.assertEqual(report.previous.select(times), 0)
        for bad in (raw.replace("iq3s_glu", "xs_glu", 1), raw.replace("complete", ""),
                    raw+"\nextra", raw.replace("225280", "225279", 1)):
            with self.assertRaises(ValueError):
                report.score(bad)
