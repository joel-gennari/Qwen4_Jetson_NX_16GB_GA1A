from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import bundle
import report


class GateProbe(unittest.TestCase):
    def test_build_and_fused_control(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"run100"
            bundle.bundle(out)
            subprocess.run(["bash", "-n", out/"run"], check=True)
            records = (out/"inputs.sha256").read_text().splitlines()
            for row in records:
                digest, name = row.split()
                self.assertEqual(sha256((out/name).read_bytes()).hexdigest(), digest)
            self.assertEqual(len(records), len(list(out.iterdir()))-1)
            run = (out/"run").read_text()
            self.assertEqual(run.count("tune/monitor.py"), 2)
            for marker in ("flock -n 9", "trap restore EXIT", "start 9>&-", "ga1a_os.smoke", "router/r88"):
                self.assertIn(marker, run)
            fixture = (out/"fixture.inc").read_text()
            for marker in ("weights(2*bank)", "fusion.gate = x + bank", "GGML_GLU_OP_SWIGLU",
                           "mul_mat_vec_q_moe<type,2,true>", "make_uint3(1,0,1)",
                           "plan14<<<1,64", "100041 : 100017", "rows=512, cols=2048",
                           "std::isfinite", "std::memcmp", "unique < 24 ? 9 : 8"):
                self.assertIn(marker, fixture)
            self.assertNotIn("down98", fixture)
            self.assertEqual(fixture.count("gate100<"), len(bundle.MODES))
            self.assertEqual(fixture.count("(x,x+bank,y,plan,b,sy)"), len(bundle.MODES))
            self.assertEqual(len(set(bundle.MODES)), len(bundle.MODES))

    def test_row_and_weight_coverage(self):
        for warps, resident, _, _, _, tiles in bundle.MODES:
            self.assertLessEqual(32*warps*resident, 1536)
            outputs = [2*(block*warps*tiles + warp + tile*warps) + side
                       for block in range(256//(warps*tiles)) for warp in range(warps)
                       for tile in range(tiles) for side in (0, 1)]
            self.assertEqual(sorted(outputs), list(range(512)))
        # Every assignment uses 64 Q8_1 blocks and eight IQ2_XS blocks per row.
        indices = [(lane//8+step*4)*8 + lane%8 for lane in range(32) for step in range(2)]
        self.assertEqual(sorted(indices), list(range(64)))
        # Check the decoder's aligned loads for both 74-byte block offsets.
        raw = bytes(range(148))
        for ib in (0, 1):
            for q in range(8):
                for word in (2*q, 2*q+1):
                    offset = 4*(ib*18+word)
                    bits = int.from_bytes(raw[offset:offset+8], "little")
                    got = (bits >> (16*(1+ib))) & 0xffffffff
                    start = ib*74 + 2 + word*4
                    self.assertEqual(got, int.from_bytes(raw[start:start+4], "little"))

    @unittest.skipUnless(shutil.which("c++"), "No local C++ compiler")
    def test_host_template_syntax(self):
        # Instantiate the candidate with declared CUDA signatures. Device code
        # generation and intrinsic math still require the guarded SM87 trial.
        header = """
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
struct block_iq2_s {uint16_t d; unsigned char qs[32],qh[8],scales[8],signs[32];};
struct block_q8_1 {int ds; signed char qs[32];};
enum ggml_type {GGML_TYPE_IQ2_XS,GGML_TYPE_IQ2_XXS,GGML_TYPE_IQ2_S};
constexpr int QK_K=256,QK8_1=32;
uint32_t lut_iq2_xs[512],lut_iq2_s[1024],flips7[128];
uint32_t __funnelshift_rc(uint32_t,uint32_t,int);
int __byte_perm(uint32_t,uint32_t,uint32_t);
int get_int_b4(const signed char *,int);
int ggml_cuda_dp4a(int,int,int);
float __half2float(uint16_t);
float __low2float(int);
float2 make_float2(float,float);
template<int> float single15(...);
template<int> float2 double15(...);
void write14(float*,float*,float*);
void ggml_cuda_pdl_sync();
void ggml_cuda_pdl_lc();
void __syncthreads();
"""
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"probe"
            bundle.bundle(out)
            code = header + (out/"tile.cuh").read_text()
            for mode in bundle.MODES:
                name = ",".join(map(str, mode))
                code += (f"template void gate100<{name}>(const void*, const void*, "
                         "const block_q8_1*, const int2*, float*, int);\n")
            subprocess.run(["c++", "-std=c++17", "-x", "c++", "-fsyntax-only", "-"],
                           input=code, text=True, check=True)

    def test_timing_and_confirmation(self):
        lines = []
        for seed in (0, 1):
            for ids in (0, 8, 24, 40):
                lines.append(f"parity xs_glu {seed} {ids} {report.COUNT}")
                if ids >= 24:
                    for r in range(24):
                        row = [100, 80, 75]+[100]*(len(bundle.MODES)-2)
                        lines.append(f"timing xs_glu {seed} {ids} {r} "+" ".join(map(str, row)))
        raw = "\n".join(lines+["complete"])
        times = report.score(raw)
        self.assertEqual(report.select(times), 2)
        times[1, 40][2] = 101
        self.assertEqual(report.select(times), 0)
        for bad in (raw.replace("xs_glu", "iq3s", 1), raw.replace("complete", ""), raw+"\nextra",
                    raw.replace(str(report.COUNT), str(report.COUNT-1), 1)):
            with self.assertRaises(ValueError):
                report.score(bad)
