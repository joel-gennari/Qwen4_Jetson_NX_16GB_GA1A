"""Offline verification of the SM87 fixture, selector decoding and layer inventory."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

import bundle
from ista98 import build


def check_grid(grid):
    if len(grid) != 512:
        raise ValueError("Missing IQ3_S grid")
    for mag in grid:
        for signs in range(16):
            spread = signs * 0x10204080
            # Emulate PRMT 0xba98, which sign-extends each input byte.
            mask = sum(255 << (8*i) for i in range(4) if spread & (128 << (8*i)))
            decoded = (mag ^ mask) + (mask & 0x01010101)
            for i in range(4):
                byte = (mag >> (8*i)) & 255
                expected = 256-byte if signs & (1 << i) else byte
                if not 1 <= byte < 128 or expected != (decoded >> (8*i)) & 255:
                    raise ValueError("IQ3_S signed magnitude mismatch")
    return len(grid)*16


def qualify(private):
    with TemporaryDirectory() as tmp:
        out = Path(tmp)/"run102"
        bundle.bundle(out)
        subprocess.run(["bash", "-n", out/"run"], check=True)
        source = build.source(private/"cuda", private, (out/"fixture.inc").read_text())
        common = (private/"ggml-common.h").read_text()  # checked in build.source
        body = common.split("GGML_TABLE_BEGIN(uint32_t, iq3s_grid, 512)", 1)[1].split("GGML_TABLE_END", 1)[0]
        selectors = check_grid([int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", body)])
        packed = build.checked(private/"packed.cuh",
                               "5040bac6b16407b4b2647d80552bc70a94889f5eace66a97ff090635245e3e38")
        command = shlex.split(build.checked(private/"command",
                              "2047d541ce496fe43263038d791cdfdf90374cc5d6638905df1600cb9ebeaa19"))
        if command[-3:] != ["probe.cu", "-o", "probe"] or not any("sm_87" in x for x in command):
            raise ValueError("Unexpected build command")
        if not all(s in packed for s in ("void write14(", "void plan14(", "ggml_cuda_op_silu_single")):
            raise ValueError("Missing packed helper")
        if ("static __global__ void mul_mat_vec_q_moe(" not in source
                or source.count("mul_mat_vec_q_moe<type,2,true>") != 1
                or source.count("gate102<") != len(bundle.MODES)):
            raise ValueError("Unexpected generated launch count")
        with (bundle.HERE.parents[1]/"ista/layers.csv").open() as f:
            layers = [int(r["layer"]) for r in csv.DictReader(f)
                      if r["role"] == "decoder" and r["gate"] == r["up"] == "IQ3_S"]
        if layers != [16, 20, 32, 33, 36, 38, 39]:
            raise ValueError("Unexpected IQ3_S pairs")
        return dict(layers=layers, selectors=selectors, modes=len(bundle.MODES),
                    probe_sha256=sha256(source.encode()).hexdigest(),
                    gate_sha256=sha256((out/"gate102.cuh").read_bytes()).hexdigest(),
                    inputs_sha256=sha256((out/"inputs.sha256").read_bytes()).hexdigest())


if __name__ == "__main__":
    print(json.dumps(qualify(Path(sys.argv[1])), indent=2))
