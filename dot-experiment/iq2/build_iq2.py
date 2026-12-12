"""Optional IQ2_XXS/XS sign lookup. Reuse the isolated IQ1_M Ninja driver."""
from pathlib import Path
import argparse
import os
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT.parent))
import build as driver

TYPES = ("iq2_xxs", "iq2_xs")


def masks():
    """Lanes 0..6 carry signs directly. Bit 7 makes parity even."""
    for i in range(128):
        bits = i | ((bin(i).count("1") & 1) << 7)
        mask = sum(255 << (8 * j) for j in range(8) if bits >> j & 1)
        yield (mask & 0xffffffff, mask >> 32)


def table(header):
    # Packed negation needs nonzero bytes so complement + 1 cannot carry.
    signs = header.split("GGML_TABLE_BEGIN(uint8_t, ksigns_iq2xs, 128)")[1].split("GGML_TABLE_END()")[0]
    codes = [int(x) for x in re.findall(r"\d+", signs)]
    if len(codes) != 128:
        raise ValueError("unexpected sign table")
    for name, n in (("iq2xxs_grid", 256), ("iq2xs_grid", 512)):
        start = "GGML_TABLE_BEGIN(uint64_t, %s, %d)" % (name, n)
        body = header.split(start)[1].split("GGML_TABLE_END()")[0]
        rows = re.findall(r"0x[0-9a-fA-F]+", body)
        if len(rows) != n:
            raise ValueError("unexpected grid size")
        for row in rows:
            vals = int(row, 16).to_bytes(8, "little")
            if not all(0 < b <= 127 for b in vals):
                raise ValueError("grid contains zero or a signed magnitude")
            words = [int.from_bytes(vals[i:i+4], "little") for i in (0, 4)]
            for code, mask in zip(codes, masks()):
                ref = bytes((-v if code & (1 << i) else v) & 255 for i, v in enumerate(vals))
                test = b"".join(((w ^ m) + (m & 0x01010101)).to_bytes(4, "little")
                                for w, m in zip(words, mask))
                if ref != test:
                    raise ValueError(f"packed sign mismatch in {name} for {row} code {code}")
    return ("static const __device__ uint2 iq2_masks[128] = {\n"
            + "\n".join("    {0x%08xu, 0x%08xu}," % m for m in masks()) + "\n};\n")


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"expected exactly one upstream occurrence of {old!r}")
    return text.replace(old, new)


def transform(original, quant):
    symbol = "vec_dot_" + quant + "_q8_1"
    start = original.index("static __device__ __forceinline__ float " + symbol + "(")
    fn = original[start:original.index("\n}", start) + 2]
    fn = replace_once(fn, symbol, "packed_" + quant)
    sign = "aux32 >> (7 * k0 / 2)" if quant == "iq2_xxs" else "q2[l0/2] >> 9"
    fn = replace_once(fn, f"const uint32_t signs = unpack_ksigns({sign});",
                      f"const uint2 signs = iq2_masks[({sign}) & 127u];")
    for i, field, pattern in [(0, "x", "0x08040201"), (1, "y", "0x80402010")]:
        fn = replace_once(fn, f"const int signs{i} = __vcmpne4(signs & {pattern}, 0);",
                          f"const uint32_t signs{i} = signs.{field};")
        fn = replace_once(fn, f"__vsub4(grid_pos.{field} ^ signs{i}, signs{i})",
                          f"int((grid_pos.{field} ^ signs{i}) + (signs{i} & 0x01010101u))")
    return fn + "\n"


def bench_kernel(src):
    # Use the pinned upstream kernel body for both event measurements.
    start = src.index("template <", src.index("// Dedicated MoE multi-token kernel."))
    kernel = src[start:src.index("\n}", start) + 2]
    kernel = replace_once(kernel, "bool has_fusion = false>", "bool has_fusion, bool packed>")
    kernel = replace_once(kernel, "get_mmvq_mmid_max_batch_for_device<type>()", "MMVQ_MAX_BATCH_SIZE")
    kernel = replace_once(kernel, "get_vdr_mmvq(type)",
                          "(type == GGML_TYPE_IQ2_XXS ? VDR_IQ2_XXS_Q8_1_MMVQ : VDR_IQ2_XS_Q8_1_MMVQ)")
    return replace_once(kernel, "constexpr vec_dot_q_cuda_t vec_dot_q_cuda = get_vec_dot_q_cuda(type);",
                        "constexpr auto vec_dot_q_cuda = type == GGML_TYPE_IQ2_XXS\n"
                        "        ? (packed ? packed_iq2_xxs : vec_dot_iq2_xxs_q8_1)\n"
                        "        : (packed ? packed_iq2_xs : vec_dot_iq2_xs_q8_1);")


def generate(work, down=False, all_down=False):
    header = (driver.SRC.parent / "ggml-common.h").read_text()
    original = (driver.SRC / "vecdotq.cuh").read_text()
    text = (driver.SRC / "mmvq.cu").read_text()
    probe = bench_kernel(text)
    if all_down:
        probe = replace_once(probe, "constexpr auto vec_dot_q_cuda = type == GGML_TYPE_IQ2_XXS",
                             "constexpr auto vec_dot_q_cuda = type == GGML_TYPE_IQ2_S ? vec_dot_iq2_s_q8_1\n"
                             "        : type == GGML_TYPE_IQ2_XXS")
    (work / "probe.cuh").write_text(probe + "\n")
    (work / "packed.cuh").write_text(table(header) + "".join(transform(original, t) for t in TYPES))
    text = replace_once(text, '#include "vecdotq.cuh"', '#include "vecdotq.cuh"\n#include "packed.cuh"')
    if down or all_down:
        kernel = (ROOT / "down.cuh").read_text()
        if all_down:
            kernel = "#define IQ2_ALL_DOWN\n" + replace_once(
                kernel, "constexpr auto dot = ", "static_assert(VDR_IQ2_S_Q8_1_MMVQ == 2);\n"
                "    constexpr auto dot = type == GGML_TYPE_IQ2_S ? vec_dot_iq2_s_q8_1 :\n"
                "                         ")
        with (work / "packed.cuh").open("a") as header_file:
            header_file.write(kernel)
        start = text.index("static void mul_mat_vec_q_moe_launch(")
        pos = text.index("    if (has_fusion) {", start)
        condition = "type == GGML_TYPE_IQ2_XXS || type == GGML_TYPE_IQ2_XS"
        if all_down:
            condition += " || type == GGML_TYPE_IQ2_S"
        text = text[:pos] + "    if constexpr (" + condition + """) {
        if (!has_fusion && !fusion.shared_up && warp_size == 32 && ncols_x == 512 &&
            nrows_x == 2048 && nchannels_dst == 8 && nchannels_y.z == 8) {
            ggml_cuda_kernel_launch(iq2_down<type>, launch_params, vx, vy, ids, dst,
                stride_row_x, stride_col_y, stride_col_dst, stride_channel_x,
                stride_channel_y, stride_channel_dst, ids_stride);
            return;
        }
    }

""" + text[pos:]
    else:
        for t in TYPES:
            text = replace_once(text, f"return vec_dot_{t}_q8_1;", f"return packed_{t};")
    (work / "mmvq.cu").write_text(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["build", "verify"])
    parser.add_argument("name")
    variants = parser.add_mutually_exclusive_group()
    variants.add_argument("--down", action="store_true", help="specialize 512 to 2048 IQ2_XXS and IQ2_XS MoE down")
    variants.add_argument("--all-down", action="store_true", help="include IQ2_S down with the upstream dot")
    args = parser.parse_args()
    work = ROOT / args.name
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.name) or work.is_symlink():
        parser.error("invalid build directory")
    os.environ.update(TMPDIR=str(work), CUDA_CACHE_PATH=str(work / "cache"))
    driver.ROOT = ROOT
    driver.generate = lambda path: generate(path, args.down, args.all_down)
    if args.stage == "build":
        mem = int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1])
        if mem <= 2.8 * 1024**2:
            raise RuntimeError("Need more than 2.8 GiB available")
        work.mkdir()
        driver.build(work)
    else:
        if (work / "libggml-cuda.so.1").is_symlink():
            raise RuntimeError("Use a fresh name for a new qualification")
        try:
            driver.verify(work)
        except subprocess.CalledProcessError as error:
            print(error.stdout or "", end="", file=sys.stderr)
            raise


if __name__ == "__main__":
    main()
