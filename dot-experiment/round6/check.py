"""Validate every IQ2 code and sign group against independent signed-byte reference."""
from pathlib import Path
import re


def check(grid, count):
    rows = re.findall(r'0x[0-9a-fA-F]+', grid)
    if len(rows) != count:
        raise ValueError("unexpected grid length")
    signs = [int(k) for k in masks]
    if len(signs) != 128:
        raise ValueError("unexpected sign table")
    for i, s in enumerate(signs):
        if s != (i | i.bit_count() % 2 << 7):
            raise ValueError("parity mismatch")
    for row in rows:
        word = int(row, 16)
        v = word.to_bytes(8, "little")
        if not all(1 <= x <= 127 for x in v):
            raise ValueError("invalid grid magnitude")
        for s in signs:
            expected = bytes((-b if s & (1 << k) else b) & 255 for k,b in enumerate(v))
            add = sum(((((s >> shift) & 15) * 0x204081) & 0x01010101) << (shift*8)
                      for shift in (0,4))
            result = (word ^ (add*255)) + add
            if result.to_bytes(8, "little") != expected:
                raise ValueError("arithmetic sign expansion mismatch")
    return len(signs)*len(rows)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    header = (root.parent.parent/"llama.cpp/ggml/src/ggml-common.h").read_text()
    packed = header.split("GGML_TABLE_BEGIN(uint8_t, ksigns_iq2xs, 128)")[1].split("GGML_TABLE_END()")[0]
    masks = re.findall(r"\d+", packed)
    for name, count in [('iq2xxs_grid',256), ('iq2xs_grid',512)]:
        table = header.split(f"GGML_TABLE_BEGIN(uint64_t, {name}, {count})")[1].split("GGML_TABLE_END()")[0]
        print(name, check(table,count), "signed groups matched")
