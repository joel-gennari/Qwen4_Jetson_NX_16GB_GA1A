"""Generate a no-model SM87 replay of the five-position IQ2_XS gate/up pair."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ista98 import bundle as down
from verify12.build import checked, once

# Warps, minimum resident blocks, step unroll, local selectors, shared activations, row pairs.
MODES = ((4, 6, 1, 1, 0, 1), (4, 6, 2, 1, 0, 1), (4, 8, 2, 1, 0, 1),
         (4, 6, 2, 1, 0, 2), (4, 6, 2, 1, 0, 4), (4, 6, 2, 1, 1, 2),
         (4, 6, 2, 1, 1, 4), (8, 3, 2, 1, 0, 1), (8, 3, 2, 1, 0, 2),
         (8, 3, 2, 1, 1, 2), (4, 6, 2, 0, 0, 1))


def launch(index, mode):
    warps, _, _, _, _, tiles = mode
    spec = ",".join(map(str, mode))
    return (f"        if (mode=={index}) gate100<{spec}>"
            f"<<<dim3({256//(warps*tiles)},40),dim3(32,{warps}),0,stream>>>"
            "(x,x+bank,y,plan,b,sy);")


def fixture(source):
    # Preserve all four ID layouts, byte comparisons, warmups and timing order.
    for old, new in (
        ("rows=2048, cols=512, width=routes*cols/QK8_1", "rows=512, cols=2048, width=cols/QK8_1"),
        ("modes=12;", f"modes={len(MODES)+1};"),
        ("weights(bank)", "weights(2*bank)"),
        ("98041 : 98017", "100041 : 100017"),
        ('GGML_TYPE_IQ3_S,block_iq3_s>("iq3s"', 'GGML_TYPE_IQ2_XS,block_iq2_xs>("xs_glu"'),
    ):
        source = once(source, old, new)
    start = source.index("        if (!mode) {")
    end = source.index("    };", start)
    native = """        if (!mode) {
            ggml_cuda_mm_fusion_args_device fusion{};
            fusion.gate = x + bank;
            fusion.glu_op = GGML_GLU_OP_SWIGLU;
            mul_mat_vec_q_moe<type,2,true><<<dim3(rows/2,routes),dim3(32,tokens),0,stream>>>(
                x,y,ids,fusion,a,cols,make_uint3(1,0,1),rows,
                steps,sy,rows*routes,rows*steps,cols/32,rows,tokens,stride);
            return;
        }
        plan14<<<1,64,0,stream>>>(ids,stride,plan);
"""
    variants = "".join(launch(i, mode)+"\n" for i, mode in enumerate(MODES, 1))
    return source[:start] + native + variants + source[end:]


def bundle(out):
    down.bundle(out)
    source = checked(out/"fixture.inc", "61eadb2e79065bcb066b2c3155a9f37d1f9c6345f015d9fa7ccbbf6cb720f0f4")
    build = checked(out/"build.py", "03733109feb5ba789c15ee3ec163b976bcd3117a81c7f9b8f1fa3d1aa9fef3e6")
    tile = checked(down.OLD/"tile.cuh", "bc2e3859d4eeed2a5954d457b17312dd0927d928d571d86eeaf27bb62132ab54")
    (out/"fixture.inc").write_text(fixture(source))
    (out/"build.py").write_text(once(build, "standalone IQ3_S", "standalone IQ2_XS gate/up"))
    (out/"tile.cuh").write_text(tile[:tile.index("// One CTA")] + (HERE/"gate.cuh").read_text())
    files = [p.name for p in out.iterdir() if p.name != "inputs.sha256"]
    (out/"inputs.sha256").write_text(down.manifest(out, files))


if __name__ == "__main__":
    bundle(Path(sys.argv[1]))
