"""Generate an isolated graph replay for the observed Q8_0 dense projection."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ista98 import bundle as prior
from verify12.build import checked, once

# Warps per block, minimum resident blocks, rows per warp, aligned X, staged Y.
MODES = ((4, 6, 1, 0, 0), (4, 6, 1, 1, 0), (8, 3, 1, 1, 0),
         (4, 6, 2, 0, 0), (4, 6, 2, 1, 0), (4, 8, 2, 1, 0),
         (8, 3, 2, 1, 0), (4, 6, 4, 1, 0), (4, 4, 4, 1, 0),
         (4, 6, 2, 1, 1), (4, 4, 4, 1, 1))


def launch(index, mode):
    warps, _, rows, _, _ = mode
    spec = ",".join(map(str, mode))
    return (f"            if (mode == {index}) dense106<{spec}>"
            f"<<<dim3({8192//(warps*rows)},1,1),dim3(32,{warps},1),0,stream>>>(w,a,out,sx,sy,sd);")


def fixture():
    source = (HERE/"fixture.inc").read_text()
    launches = "\n".join(launch(i, mode) for i, mode in enumerate(MODES, 1))
    return once(once(source, "@MODES@", str(len(MODES)+1)), "@LAUNCHES@", launches)


def bundle(out):
    prior.bundle(out)
    build = checked(out/"build.py", "03733109feb5ba789c15ee3ec163b976bcd3117a81c7f9b8f1fa3d1aa9fef3e6")
    checked(out/"run", "b304609f0c2926b53762045edf8e2615cc94a8b908c0494544f42829cddb263f")
    (out/"build.py").write_text(once(build, "IQ3_S probe against the native multi-token MoE",
                                   "Q8_0 dense probe against the native multi-token MMVQ"))
    (out/"fixture.inc").write_text(fixture())
    (out/"tile.cuh").write_bytes((HERE/"dense106.cuh").read_bytes())
    files = [p.name for p in out.iterdir() if p.name != "inputs.sha256"]
    (out/"inputs.sha256").write_text(prior.manifest(out, files))


if __name__ == "__main__":
    bundle(Path(sys.argv[1]))
