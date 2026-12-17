from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import bundle
import check
import report


class IQ2SGate(unittest.TestCase):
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
            decoder = (out/"decode71.cuh").read_text()
            qualified = (bundle.HERE.parent/"down71/tile.cuh").read_text()
            self.assertTrue(qualified.startswith(decoder))
            self.assertEqual(sha256(qualified.encode()).hexdigest(), bundle.QUALIFIED)
            kernel = (out/"gate105.cuh").read_text()
            self.assertNotIn("#include", kernel)
            self.assertNotIn("IQ2_XS", kernel)
            self.assertEqual(kernel.count("decode71<GGML_TYPE_IQ2_S,pair,local>"), 2)
            self.assertIn("table[k] = lut_iq2_s[k]", kernel)
            self.assertIn("write14(first,u,g)", kernel)
            self.assertIn("write14(second,v,h)", kernel)
            self.assertIn("'gate105.cuh'", (out/"build.py").read_text())
            fixture = (out/"fixture.inc").read_text()
            self.assertEqual(fixture.count("gate105<"), len(bundle.MODES))
            for marker in ("weights(2*bank)", "fusion.gate = x + bank", "GGML_GLU_OP_SWIGLU",
                           "mul_mat_vec_q_moe<type,2,true>", "make_uint3(1,0,1)",
                           "plan14<<<1,64", "105041 : 105017", "rows=512, cols=2048",
                           "std::isfinite", "std::memcmp", "unique < 24 ? 9 : 8",
                           'trial<GGML_TYPE_IQ2_S,block_iq2_s>("iq2s_glu"'):
                self.assertIn(marker, fixture)

    def test_aligned_words(self):
        # Two adjacent 82-byte IQ2_S blocks start on alternate half-words.
        raw = bytes(range(164))
        for ib in range(2):
            for q in range(8):
                for index in (q, q+8):  # codes and explicit signs
                    offset = 4*(ib*20+index)
                    bits = int.from_bytes(raw[offset:offset+8], "little")
                    got = (bits >> (16*(1+ib))) & 0xffffffff
                    start = ib*82+2+index*4
                    self.assertEqual(got, int.from_bytes(raw[start:start+4], "little"))

    def test_unsigned_grid_and_signed_codes(self):
        mags, codes = [0x0808080808080808]*1024, [0]*1024
        self.assertEqual(check.check_grid(mags, codes), 262144)
        for invalid in ([0]*1023, [1]*1024, [4]*1024):
            with self.assertRaises(ValueError):
                check.check_grid(mags, invalid)
        for high in range(256):
            for i in range(4):
                self.assertEqual((high << (8-2*i)) & 768, ((high >> (2*i)) & 3) << 8)

    @unittest.skipUnless(shutil.which("c++"), "No C++ compiler")
    def test_instantiation(self):
        # Host-only C++ template check. Real PTX, numerical and graph validation
        # remain the responsibility of the guarded SM87 run.
        code = """
#include <cstdint>
#include <type_traits>
#define __device__
#define __global__
#define __shared__
#define __forceinline__ inline
#define __launch_bounds__(a,b)
struct dim {unsigned x,y;} threadIdx, blockIdx;
struct int2 {int x,y;};
struct float2 {float x,y;};
struct block_iq2_xs {uint16_t d,qs[32]; unsigned char scales[8];};
struct block_iq2_s {uint16_t d; unsigned char qs[64],qh[8],scales[8];};
struct block_q8_1 {int ds; signed char qs[32];};
enum ggml_type {GGML_TYPE_IQ2_XS,GGML_TYPE_IQ2_XXS,GGML_TYPE_IQ2_S};
constexpr int QK_K=256,QK8_1=32;
uint32_t lut_iq2_s[1024],lut_iq2_xs[512],flips7[128];
uint32_t __funnelshift_rc(uint32_t,uint32_t,int);
int __byte_perm(uint32_t,uint32_t,uint32_t);
template<int> float single15(...);
template<int> float2 double15(...);
int get_int_b4(const signed char*,int);
int ggml_cuda_dp4a(int,int,int);
float __half2float(uint16_t);
float __low2float(int);
float2 make_float2(float,float);
void write14(float*,float*,float*);
void ggml_cuda_pdl_sync();
void ggml_cuda_pdl_lc();
void __syncthreads();
#include "tile.cuh"
"""
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"probe"
            bundle.bundle(out)
            for mode in bundle.MODES:
                name = ",".join(map(str, mode))
                code += (f"template void gate105<{name}>(const void*, const void*, "
                         "const block_q8_1*, const int2*, float*, int);\n")
            subprocess.run(["c++", "-std=c++17", "-x", "c++", "-fsyntax-only", "-"],
                           cwd=out, input=code, text=True, check=True)

    def test_measurements(self):
        lines = []
        for seed in range(2):
            for ids in (0, 8, 24, 40):
                lines.append(f"parity iq2s_glu {seed} {ids} 225280")
                if ids >= 24:
                    for r in range(24):
                        row = [100, 80, 75]+[100]*(len(bundle.MODES)-2)
                        lines.append(f"timing iq2s_glu {seed} {ids} {r} "+" ".join(map(str, row)))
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
        for bad in (raw.replace("iq2s_glu", "xs_glu", 1), raw.replace("complete", ""),
                    raw+"\nextra", raw.replace("225280", "225279", 1)):
            with self.assertRaises(ValueError):
                report.score(bad)
