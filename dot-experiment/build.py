"""Build a private CUDA backend, then expose it only after a GPU parity check."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shlex
import subprocess

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent / "llama.cpp"
BUILD = REPO / "build"
SRC = REPO / "ggml/src/ggml-cuda"
PIN = "1f48d0c2dfbd2677bfd728649b71ef49e93afa80"
SYMBOL = "vec_dot_iq1_m_q8_1"


def table(header):
    """Expand the original grid to two packed signed-byte vectors per index."""
    if "#define IQ1M_DELTA 0.125f" not in header:
        raise ValueError("Expected IQ1M_DELTA = 1/8")
    body = header.split("GGML_TABLE_BEGIN(uint32_t, iq1s_grid_gpu, NGRID_IQ1S)")[1]
    grid = [int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", body.split("GGML_TABLE_END()")[0])]
    if len(grid) != 2048:
        raise ValueError("Unexpected IQ1S grid length")
    for sign in (0, 1):
        for entry in grid:
            def word(shift):
                lanes = [(entry >> (shift + lane * 8)) & 15 for lane in range(4)]
                if max(lanes) > 2:
                    raise ValueError("Grid has non-ternary values")
                bs = bytes((8 * x - 7 - sign * 2) & 255 for x in lanes)
                return int.from_bytes(bs, "little", signed=True)
            yield "    {%d, %d}," % (word(0), word(4))


def generate(work):
    header = (SRC.parent / "ggml-common.h").read_text()
    original = (SRC / "vecdotq.cuh").read_text()
    start = original.index("static __device__ __forceinline__ float " + SYMBOL + "(")
    end = original.index("\n}", start) + 2
    fn = original[start:end].replace(SYMBOL, "dot_packed_iq1_m")
    a = fn.index("    float sumf[2]")
    b = fn.index("    const uint16_t * sc = ", a)
    # Keep the upstream scale decode. All corrections are exact multiples of 1/8.
    fn = fn[:a] + (ROOT / "packed.inc").read_text() + "\n" + fn[b:]
    before = "return d * ((sumi[0] + sumf[0]) * sc0 + (sumi[1] + sumf[1]) * sc1);"
    if fn.count(before) != 1:
        raise ValueError("Changed IQ1_M expression")
    fn = fn.replace(before, "return (d * 0.125f) * (sumi[0] * sc0 + sumi[1] * sc1);")
    (work / "packed.cuh").write_text("static const __device__ int2 iq1m_packed[4096] = {\n"
                                    + "\n".join(table(header)) + "\n};\n" + fn + "\n")
    text = (SRC / "mmvq.cu").read_text()
    marker = '#include "vecdotq.cuh"'
    if text.count(marker) != 1 or text.count("return " + SYMBOL + ";") != 1:
        raise ValueError("Changed MMVQ source")
    text = text.replace(marker, marker + '\n#include "packed.cuh"')
    (work / "mmvq.cu").write_text(text.replace("return " + SYMBOL + ";", "return dot_packed_iq1_m;"))


def build(work):
    # Ninja only prints the original commands. All new files go in work.
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    if commit != PIN:
        raise RuntimeError("Expected llama.cpp " + PIN)
    generate(work)
    lines = subprocess.check_output(["ninja", "-t", "commands", "ggml-cuda"],
                                    cwd=BUILD, text=True).splitlines()
    compile_line, = [x for x in lines if " -c " + str(SRC / "mmvq.cu") + " " in x]
    link_line, = [x for x in lines if " -shared " in x and " -o bin/libggml-cuda.so." in x]
    compile_args = shlex.split(compile_line)
    obj = compile_args[compile_args.index("-o") + 1]
    flags = compile_args[:compile_args.index("-MD")] + ["-I" + str(SRC), "-I" + str(work)]
    if not any("sm_87" in x for x in flags):
        raise ValueError("Expected sm_87 in compile flags")
    link = shlex.split(link_line.removeprefix(": && ").removesuffix(" && :"))
    if link.count(obj) != 1:
        raise ValueError("Expected one MMVQ object")
    link[link.index(obj)] = str(work / "mmvq.o")
    link[link.index("-o") + 1] = str(work / "candidate.so")
    link = [str(BUILD / x) if not x.startswith("-") and not Path(x).is_absolute()
            and (BUILD / x).is_file() else x for x in link]
    commands = [flags + ["-c", "mmvq.cu", "-o", "mmvq.o"], link,
                flags + [str(ROOT / "parity.cu"), "-o", "parity"]]
    (work / "commands.txt").write_text("\n".join(map(shlex.join, commands)) + "\n")
    for args in commands:
        print("Building", args[args.index("-o") + 1], flush=True)
        subprocess.run(args, cwd=work, check=True)


def verify(work):
    result = subprocess.check_output([str(work / "parity")], cwd=work, text=True)
    print(result, end="")
    with (work / "candidate.so").open("rb") as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    print("Backend SHA256", h.hexdigest())
    (work / "qualification.txt").write_text(PIN + "\n" + result + h.hexdigest() + "\n")
    (work / "libggml-cuda.so.1").symlink_to("candidate.so")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["build", "verify"])
    parser.add_argument("name", help="new local build directory, e.g. run1")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.name):
        parser.error("invalid build name")
    work = ROOT / args.name
    if work.is_symlink():
        parser.error("refusing a linked build directory")
    os.environ.update(TMPDIR=str(work), CUDA_CACHE_PATH=str(work / "cache"))
    if args.stage == "build":
        work.mkdir()
        build(work)
    else:
        verify(work)
