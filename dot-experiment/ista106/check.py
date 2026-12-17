"""Offline provenance check for the five-position Q8_0 experiment."""
from hashlib import sha256
import json
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

import bundle
from ista98 import build


def observed():
    path = bundle.HERE.parents[1]/"results/2026-12-17/lab-104/trace/dense.json"
    evidence = json.loads(path.read_text())
    match, = [item for item in evidence["dense"] if item["format"] == "Q8_0" and item["grid"] == [4096, 1, 1]]
    shape = dict(type=8, k=256, rows=8192, positions=5, weight_stride=8, activation_stride=16, output_stride=8192,
                 channels_x=1, channels_y=1, channels_dst=1, samples_x=1, samples_dst=1,
                 gx=4096, gy=1, gz=1, bx=32, by=2, bz=1)
    if (match["match"] != "unique" or match["block"] != [32, 2, 1] or match["host_shapes"] != [shape]
            or match["calls_per_pass"] != 80 or match["recorded_calls"] != 80*evidence["passes"]):
        raise ValueError("Requalify the projection shape")
    return shape


def qualify(private):
    with TemporaryDirectory() as tmp:
        out = Path(tmp)/"run106"
        bundle.bundle(out)
        subprocess.run(["bash", "-n", out/"run"], check=True)
        source = build.source(private/"cuda", private, (out/"fixture.inc").read_text())
        vec = (private/"cuda/vecdotq.cuh").read_text()  # pinned in build.source
        build.checked(private/"packed.cuh", "5040bac6b16407b4b2647d80552bc70a94889f5eace66a97ff090635245e3e38")
        command = shlex.split(build.checked(private/"command",
                              "2047d541ce496fe43263038d791cdfdf90374cc5d6638905df1600cb9ebeaa19"))
        if command[-3:] != ["probe.cu", "-o", "probe"] or not any("sm_87" in x for x in command):
            raise ValueError("Unexpected build command")
        if ("static __global__ void mul_mat_vec_q(" not in source
                or source.count("mul_mat_vec_q<GGML_TYPE_Q8_0,5,false,false,false>") != 1
                or "return d8_0*d8_1 * ((T) sumi);" not in vec
                or "#define VDR_Q8_0_Q8_1_MMVQ 2" not in vec
                or source.count("dense106<") != len(bundle.MODES)):
            raise ValueError("Unexpected control or generated launch count")
        return dict(shape=observed(), modes=len(bundle.MODES),
                    probe_sha256=sha256(source.encode()).hexdigest(),
                    kernel_sha256=sha256((out/"tile.cuh").read_bytes()).hexdigest(),
                    inputs_sha256=sha256((out/"inputs.sha256").read_bytes()).hexdigest())


if __name__ == "__main__":
    print(json.dumps(qualify(Path(sys.argv[1])), indent=2))
