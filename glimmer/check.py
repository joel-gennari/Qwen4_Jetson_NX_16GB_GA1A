"""Read-only Glimmer intake. No engine, networking or service operations."""
import argparse
import json
from pathlib import Path

from portability.inventory import file_hash, inspect_layout

PIN = json.loads(Path(__file__).with_name("iq2_s.json").read_text())


def verify(root):
    target = root / "weights" / PIN["filename"]
    if target.stat().st_size != PIN["size_bytes"]:
        raise ValueError("IQ2_S file length differs from the pinned release")
    with (root / "source" / "llama.tar.gz").open("rb") as archive:
        if file_hash(archive) != PIN["source_archive_sha256"]:
            raise ValueError("llama.cpp archive digest mismatch")
    header, layout = inspect_layout(target, hash_weights=True)
    if header.pop("weight_file_sha256") != PIN["sha256"]:
        raise ValueError("IQ2_S weight digest mismatch")
    if header != PIN["header"] or layout.get("token_embd.weight") != PIN["embedding"]:
        raise ValueError("Unexpected GGUF metadata or tensor layout")


def fp16_mib(context):
    """Ideal single-slot KV payload. 13 global layers and 39 sliding layers."""
    if not 1 <= context <= PIN["header"]["trained_context"]:
        raise ValueError("Context outside the trained range")
    positions = 13 * context + 39 * min(context, 2048)
    # Two KV heads with 128 key and 128 value elements each, two bytes per element.
    return positions * 2 * (128 + 128) * 2 / (1 << 20)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, help="verify both complete files under this root")
    args = parser.parse_args()
    if args.stage:
        verify(args.stage)
        print("Verified IQ2_S weights, GGUF header, tensor layout and llama.cpp archive")
    else:
        print("Estimates only. No files verified.")
    for k in (8, 16, 32, 64):
        print(f"{k}K ideal FP16 KV payload: {fp16_mib(k * 1024):g} MiB")


if __name__ == "__main__":
    main()
