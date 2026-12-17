"""A standalone SM87 IQ3_S gate/up probe with an independently linkable header."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ista98.bundle import manifest, tile
from ista100 import bundle as prior
from verify12.build import checked, once

MODES = prior.MODES
DECODER = "3325f4cdb97bb48e416bdb3a413cb59900dea930a4009a5e94508b1d5cd38fd5"
QUALIFIED = "1310d9fe9e24fad639333b6314cef5fee4678a7da1f8aa89049b6544fcf91f46"


def gate():
    # Reuse the exact two-step warp reduction and planner layout from Round 100.
    src = checked(prior.HERE/"gate.cuh", "4e9657d1216637e5b10386c8aaf5a3c9bce7326c8e0c60a9a8279623b9282249")
    src = once(src, "sizeof(block_iq2_xs) == 74", "sizeof(block_iq3_s) == 110")
    src = once(src, "local ? 640", "local ? 512")
    src = once(src, "k < 640", "k < 512")
    src = once(src, "k < 512 ? lut_iq2_xs[k] : flips7[k-512]", "iq3s_grid[k]")
    return (src.replace("swiglu100", "swiglu102").replace("gate100(", "gate102(")
            .replace("decode71<GGML_TYPE_IQ2_XS,", "decode98<GGML_TYPE_IQ3_S,"))


def bundle(out):
    prior.bundle(out)
    original = checked(out/"fixture.inc", "114060de526c3883a814b3f6a7359f7318508c9c8eb9df940b9150f491b47472")
    build = checked(out/"build.py", "06dd5089558a188b9f094b2ac44f4c681680acd6fb98d23f48e4ccde543b043f")
    checked(out/"run", "b304609f0c2926b53762045edf8e2615cc94a8b908c0494544f42829cddb263f")
    decoder = checked(HERE.parent/"ista98/iq3.cuh", DECODER)
    qualified = tile()
    if sha256(qualified.encode()).hexdigest() != QUALIFIED or not qualified.startswith(decoder):
        raise ValueError("Requalify the Round 99 decoder")
    source = once(original, "100041 : 100017", "102041 : 102017")
    source = once(source, 'GGML_TYPE_IQ2_XS,block_iq2_xs>("xs_glu"',
                  'GGML_TYPE_IQ3_S,block_iq3_s>("iq3s_glu"')
    (out/"fixture.inc").write_text(source.replace("gate100<", "gate102<"))
    # Standalone bench needs decode98. An integration must use the identical
    # decoder already in the Round 99 iq3.cuh, and include only gate102.cuh.
    (out/"decode98.cuh").write_text(decoder)
    (out/"gate102.cuh").write_text(gate())
    (out/"tile.cuh").write_text('#include "decode98.cuh"\n#include "gate102.cuh"\n')
    build = once(build, "standalone IQ2_XS", "standalone IQ3_S")
    build = once(build, "    (out/'tile.cuh').write_bytes((HERE/'tile.cuh').read_bytes())",
                 """    for name in ('tile.cuh', 'decode98.cuh', 'gate102.cuh'):
        (out/name).write_bytes((HERE/name).read_bytes())""")
    (out/"build.py").write_text(build)
    files = [p.name for p in out.iterdir() if p.name != "inputs.sha256"]
    (out/"inputs.sha256").write_text(manifest(out, files))


if __name__ == "__main__":
    bundle(Path(sys.argv[1]))
