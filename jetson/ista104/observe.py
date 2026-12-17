"""Extract only bounded numeric shape records and known dispatch tags."""
import json
from pathlib import Path
import re

FIELDS = ("type", "k", "rows", "positions", "weight_stride", "activation_stride", "output_stride",
          "channels_x", "channels_y", "channels_dst", "samples_x", "samples_dst",
          "gx", "gy", "gz", "bx", "by", "bz")


def validate(values):
    if len(values) != len(FIELDS) or any(type(x) is not int or not 0 < x <= 2147483647 for x in values):
        raise ValueError("Invalid shape record")
    record = dict(zip(FIELDS, values))
    typ = record["type"]
    if typ not in (8, 23) or record["positions"] != 5:
        raise ValueError("Unexpected dispatch")
    if (record["weight_stride"] * (32 if typ == 8 else 256) < record["k"]
            or record["activation_stride"]*32 < record["k"] or record["output_stride"] < record["rows"]):
        raise ValueError("Unexpected strides")
    return record


def parse(content, gates):
    if sorted(set(re.findall(rb"ISTA_DOWN98 (\w+ mode=\d+)", content))) != [b"iq3s mode=7"]:
        raise ValueError("Missing IQ3_S down dispatch")
    expected = sorted(f"{kind} mode={m}" for kind, m in gates.items())
    seen = sorted(set(tag.decode() for tag in re.findall(rb"ISTA_GATE (\w+ mode=\d+)", content)))
    if seen != expected:
        raise ValueError("Unexpected gate dispatch")
    shapes = []
    for line in content.splitlines():
        if b"ISTA_DENSE104 " not in line:
            continue
        values = line.partition(b"ISTA_DENSE104 ")[2].split()
        if any(not x.isdigit() for x in values):
            raise ValueError("Non-numeric or overflowing dispatch record")
        shape = validate([int(x) for x in values])
        if shape in shapes or sum(s["type"] == shape["type"] for s in shapes) >= 16:
            raise ValueError("Unexpected duplicate or excess dispatches")
        shapes.append(shape)
    if {s["type"] for s in shapes} != {8, 23}:
        raise ValueError("Missing MMVQ dispatch type")
    return dict(gates=seen, down98="iq3s mode=7", shapes=shapes)


def collect(content):
    pins = json.loads(Path(__file__).with_name("control.json").read_text())
    return parse(content, pins["gates"])
