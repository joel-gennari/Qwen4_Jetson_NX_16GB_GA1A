"""Validate the private source inputs, standalone probe and IQ2_XS sign selectors offline."""
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

import bundle
from ista98 import build


def selectors(common, packed):
    def values(text, prefix):
        body = text.split(prefix, 1)[1].split("}", 1)[0].split("GGML_TABLE_END", 1)[0]
        return [int(v, 0) for v in re.findall(r"0x[0-9a-fA-F]+|[0-9]+", body)]
    signs = values(common, "GGML_TABLE_BEGIN(uint8_t, ksigns_iq2xs, 128)")
    grid = values(common, "GGML_TABLE_BEGIN(uint64_t, iq2xs_grid, 512)")
    magnitudes = values(packed, "lut_iq2_xs[512] = {")
    flips = values(packed, "flips7[128] = {")
    if list(map(len, (signs, grid, magnitudes, flips))) != [128, 512, 512, 128]:
        raise ValueError("Unexpected table lengths")
    palette = (8, 25, 43, 0, -8, -25, -43, 0)
    for code in range(65536):
        index, pattern = code & 511, code >> 9
        perm = magnitudes[index] | flips[pattern]
        for j in range(8):
            byte = (grid[index] >> (8*j)) & 255
            expected = -byte if signs[pattern] & (1 << j) else byte
            digit = (perm >> (4*j)) & 15
            if digit >= 8 or palette[digit] != expected:
                raise ValueError("Selector mismatch")
    return 65536


def qualify(private):
    with TemporaryDirectory() as tmp:
        out = Path(tmp)/"gate100"
        bundle.bundle(out)
        subprocess.run(["bash", "-n", out/"run"], check=True)
        source = build.source(private/"cuda", private, (out/"fixture.inc").read_text())
        packed = build.checked(private/"packed.cuh",
                               "5040bac6b16407b4b2647d80552bc70a94889f5eace66a97ff090635245e3e38")
        command = shlex.split(build.checked(private/"command",
                              "2047d541ce496fe43263038d791cdfdf90374cc5d6638905df1600cb9ebeaa19"))
        if command[-3:] != ["probe.cu", "-o", "probe"] or not any("sm_87" in x for x in command):
            raise ValueError("Unexpected command")
        count = selectors((private/"ggml-common.h").read_text(), packed)
        if source.count("mul_mat_vec_q_moe<type,2,true>") != 1 or source.count("gate100<") != len(bundle.MODES):
            raise ValueError("Unexpected generated launch count")
        if "static __global__ void mul_mat_vec_q_moe(" not in source:
            raise ValueError("Missing reference implementation")
        return dict(selectors=count, modes=len(bundle.MODES), probe_sha256=hashlib.sha256(source.encode()).hexdigest(),
                    inputs_sha256=hashlib.sha256((out/"inputs.sha256").read_bytes()).hexdigest())


if __name__ == "__main__":
    print(json.dumps(qualify(Path(sys.argv[1])), indent=2))
