"""Offline verification of all IQ2_S selector/sign combinations and private inputs."""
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


def check_grid(grid, packed):
    if len(grid) != 1024 or len(packed) != 1024:
        raise ValueError("Incomplete IQ2_S selector table")
    palette = (8, 25, 43, 0, -8, -25, -43, 0)
    for signs in range(256):
        flags = (((signs & 85)*0x104104) & 0x04040404) | (((signs & 170)*0x820820) & 0x40404040)
        for value, code in zip(grid, packed):
            perm = code | flags
            for i in range(8):
                mag = (value >> (8*i)) & 255
                expected = -mag if signs & (1 << i) else mag
                digit = (perm >> (4*i)) & 15
                if not mag or digit >= 8 or palette[digit] != expected:
                    raise ValueError("IQ2_S signed selector mismatch")
    return len(grid)*256


def qualify(private):
    with TemporaryDirectory() as tmp:
        out = Path(tmp)/"run105"
        bundle.bundle(out)
        subprocess.run(["bash", "-n", out/"run"], check=True)
        source = build.source(private/"cuda", private, (out/"fixture.inc").read_text())
        common = (private/"ggml-common.h").read_text()  # pinned in build.source
        packed = build.checked(private/"packed.cuh",
                               "5040bac6b16407b4b2647d80552bc70a94889f5eace66a97ff090635245e3e38")
        body = common.split("GGML_TABLE_BEGIN(uint64_t, iq2s_grid, 1024)", 1)[1].split("GGML_TABLE_END", 1)[0]
        table = packed.split("lut_iq2_s[1024] = {", 1)[1].split("}", 1)[0]
        selectors = check_grid(*([int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", s)] for s in (body, table)))
        command = shlex.split(build.checked(private/"command",
                              "2047d541ce496fe43263038d791cdfdf90374cc5d6638905df1600cb9ebeaa19"))
        if command[-3:] != ["probe.cu", "-o", "probe"] or not any("sm_87" in x for x in command):
            raise ValueError("Unexpected build command")
        if not all(s in packed for s in ("void write14(", "void plan14(", "ggml_cuda_op_silu_single")):
            raise ValueError("Missing packed helper")
        if ("static __global__ void mul_mat_vec_q_moe(" not in source
                or source.count("mul_mat_vec_q_moe<type,2,true>") != 1
                or source.count("gate105<") != len(bundle.MODES)):
            raise ValueError("Unexpected generated launch count")
        root = bundle.HERE.parents[1]
        with (root/"ista/layers.csv").open() as f:
            layers = [int(r["layer"]) for r in csv.DictReader(f)
                      if r["role"] == "decoder" and r["gate"] == r["up"] == "IQ2_S"]
        if layers != [19, 28, 35]:
            raise ValueError("Unexpected IQ2_S pairs")
        receipt = root/"results/2026-12-17/lab-103/ista103/pairs/qualification.txt"
        if f"{bundle.QUALIFIED}  tile.cuh" not in receipt.read_text().splitlines():
            raise ValueError("Requalify decode71 against the current control")
        return dict(layers=layers, selectors=selectors, modes=len(bundle.MODES),
                    probe_sha256=sha256(source.encode()).hexdigest(),
                    gate_sha256=sha256((out/"gate105.cuh").read_bytes()).hexdigest(),
                    decoder_sha256=sha256((out/"decode71.cuh").read_bytes()).hexdigest(),
                    inputs_sha256=sha256((out/"inputs.sha256").read_bytes()).hexdigest())


if __name__ == "__main__":
    print(json.dumps(qualify(Path(sys.argv[1])), indent=2))
