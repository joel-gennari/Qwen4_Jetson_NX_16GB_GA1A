"""Generate the standalone IQ2_S gate/up test and a separate integration header."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ista98.bundle import manifest
from ista100 import bundle as prior
from verify12.build import checked, once

MODES = prior.MODES
QUALIFIED = "bc2e3859d4eeed2a5954d457b17312dd0927d928d571d86eeaf27bb62132ab54"


def gate():
    # IQ2_S has a ten-bit magnitude index and an explicit sign byte. Its
    # decode71 path needs only a 1024-word magnitude table.
    src = checked(prior.HERE/"gate.cuh", "4e9657d1216637e5b10386c8aaf5a3c9bce7326c8e0c60a9a8279623b9282249")
    src = once(src, "sizeof(block_iq2_xs) == 74", "sizeof(block_iq2_s) == 82")
    src = once(src, "local ? 640", "local ? 1024")
    src = once(src, "k < 640", "k < 1024")
    src = once(src, "k < 512 ? lut_iq2_xs[k] : flips7[k-512]", "lut_iq2_s[k]")
    return (src.replace("swiglu100", "swiglu105").replace("gate100(", "gate105(")
            .replace("decode71<GGML_TYPE_IQ2_XS,", "decode71<GGML_TYPE_IQ2_S,"))


def bundle(out):
    prior.bundle(out)
    original = checked(out/"fixture.inc", "114060de526c3883a814b3f6a7359f7318508c9c8eb9df940b9150f491b47472")
    build = checked(out/"build.py", "06dd5089558a188b9f094b2ac44f4c681680acd6fb98d23f48e4ccde543b043f")
    checked(out/"run", "b304609f0c2926b53762045edf8e2615cc94a8b908c0494544f42829cddb263f")
    decoder = checked(HERE.parent/"down71/tile.cuh", QUALIFIED).split("// One CTA")[0]
    source = once(original, "100041 : 100017", "105041 : 105017")
    source = once(source, 'GGML_TYPE_IQ2_XS,block_iq2_xs>("xs_glu"',
                  'GGML_TYPE_IQ2_S,block_iq2_s>("iq2s_glu"')
    (out/"fixture.inc").write_text(source.replace("gate100<", "gate105<"))
    (out/"decode71.cuh").write_text(decoder)
    (out/"gate105.cuh").write_text(gate())
    (out/"tile.cuh").write_text('#include "decode71.cuh"\n#include "gate105.cuh"\n')
    build = once(build, "standalone IQ2_XS", "standalone IQ2_S")
    build = once(build, "    (out/'tile.cuh').write_bytes((HERE/'tile.cuh').read_bytes())",
                 """    for name in ('tile.cuh', 'decode71.cuh', 'gate105.cuh'):
        (out/name).write_bytes((HERE/name).read_bytes())""")
    (out/"build.py").write_text(build)
    files = [p.name for p in out.iterdir() if p.name != "inputs.sha256"]
    (out/"inputs.sha256").write_text(manifest(out, files))


if __name__ == "__main__":
    bundle(Path(sys.argv[1]))
