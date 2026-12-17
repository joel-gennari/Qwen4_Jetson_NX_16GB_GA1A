"""Read-only GGUF v3 preflight. No llama.cpp imports or inference. Python 3.10+."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct

PIN = "1f48d0c2dfbd2677bfd728649b71ef49e93afa80"
FORMAT = "qwen4-preflight-1"
NUMBERS = {0:"B", 1:"b", 2:"H", 3:"h", 4:"I", 5:"i", 6:"f", 7:"?", 10:"Q", 11:"q", 12:"d"}
STRING, ARRAY = 8, 9
TYPES = {8:"Q8_0", 16:"IQ2_XXS", 17:"IQ2_XS", 20:"IQ4_NL", 22:"IQ2_S", 29:"IQ1_M"}


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def file_hash(f):
    f.seek(0)
    h = hashlib.sha256()
    for block in iter(lambda: f.read(4 << 20), b""):
        h.update(block)
    return h.hexdigest()


class Header:
    def __init__(self, stream):
        self.f = stream
        self.remaining = 256 << 20

    def take(self, size):
        if size > self.remaining:
            raise ValueError("header exceeds 256 MiB limit")
        self.remaining -= size
        data = self.f.read(size)
        if len(data) != size:
            raise ValueError("truncated GGUF header")
        return data

    def num(self, code="I"):
        return struct.unpack("<"+code, self.take(struct.calcsize("<"+code)))[0]

    def string(self):
        return self.take(self.num("Q"))

    def value(self, kind):
        if kind == STRING:
            return self.string()
        if kind in NUMBERS:
            return self.num(NUMBERS[kind])
        if kind != ARRAY:
            raise ValueError(f"unsupported GGUF field type {kind}")
        subtype, length = self.num(), self.num("Q")
        if length > 4_000_000:
            raise ValueError("oversized GGUF metadata array")
        h = hashlib.sha256()
        if subtype == STRING:
            for _ in range(length):
                s = self.string()
                h.update(struct.pack("<Q", len(s)))
                h.update(s)
        elif subtype in NUMBERS:
            h.update(self.take(length * struct.calcsize("<"+NUMBERS[subtype])))
        else:
            raise ValueError("unsupported GGUF array element")
        return {"count":length, "type":subtype, "sha256":h.hexdigest()}


def inspect(path, hash_weights=False):
    """Fingerprint metadata without exposing tokenizer strings or templates."""
    return inspect_layout(path, hash_weights)[0]


def inspect_layout(path, hash_weights=False):
    """Return the inventory and the tensor names, dimensions and types behind its digest."""
    with Path(path).open("rb") as stream:
        reader = Header(stream)
        if reader.take(4) != b"GGUF" or reader.num() != 3:
            raise ValueError("expected little-endian GGUF v3")
        count, keys = reader.num("Q"), reader.num("Q")
        if not 0 < count <= 250_000 or keys > 100_000:
            raise ValueError("unsupported tensor or metadata count")
        values = {}
        for _ in range(keys):
            key = reader.string().decode()
            if key in values:
                raise ValueError("duplicate metadata key")
            kind = reader.num()
            value = reader.value(kind)
            if isinstance(value, bytes):
                value = value.decode() if key == "general.architecture" else hashlib.sha256(value).hexdigest()
            values[key] = value

        arch = values.get("general.architecture")
        tokens = values.get("tokenizer.ggml.tokens", {})
        if not isinstance(tokens, dict) or (arch is not None and not isinstance(arch, str)):
            raise ValueError("invalid architecture or vocabulary field")
        tokenizer = {k:v for k,v in values.items() if k.startswith("tokenizer.") and "chat_template" not in k}
        template = {k:v for k,v in values.items() if "chat_template" in k}
        params = {k:v for k,v in values.items() if k.startswith(str(arch)+".")}
        layout, types, expert_shapes = {}, Counter(), Counter()
        for _ in range(count):
            name = reader.string().decode()
            ndim = reader.num()
            if not 1 <= ndim <= 4 or name in layout:
                raise ValueError("invalid tensor rank or duplicate name")
            dims = [reader.num("Q") for _ in range(ndim)]
            if not all(dims):
                raise ValueError("zero tensor dimension")
            typ = reader.num()
            reader.num("Q")  # Ignore data offsets. Only shapes and types enter the layout digest.
            layout[name] = [dims, typ]
            label = TYPES.get(typ, str(typ))
            types[label] += 1
            if "_exps." in name:
                operator = name.split(".")[-2]
                expert_shapes[f"{operator} {label} {'x'.join(map(str,dims))}"] += 1

        result = {
            "architecture":arch, "block_count":params.get(f"{arch}.block_count"),
            "trained_context":params.get(f"{arch}.context_length"),
            "experts_used":params.get(f"{arch}.expert_used_count"),
            "parameters_sha256":fingerprint(params) if params else None,
            "token_count":tokens.get("count"), "token_order_sha256":tokens.get("sha256"),
            "tokenizer_sha256":fingerprint(tokenizer) if tokenizer else None,
            "templates_sha256":fingerprint(template) if template else None,
            "tensor_layout_sha256":fingerprint(layout), "types":dict(types),
            "expert_shapes":dict(expert_shapes), "split_count":values.get("split.count"),
            "split_index":values.get("split.no"), "metadata_sha256":fingerprint(values),
            "weight_file_sha256":file_hash(stream) if hash_weights else None,
        }
        return result, layout


def review(current, previous=None):
    notes = []
    if current["llama_revision"] != PIN:
        notes.append("Upstream differs from the pinned patch base. Rebase and rebuild all overrides.")
    target = current["target"]
    for key in ("architecture", "token_order_sha256", "templates_sha256"):
        if not target[key]:
            notes.append(f"Missing target {key}. Verify the effective runtime configuration.")
    if target["split_count"] and target["split_count"] > 1:
        table = current["ple"]
        if (target["split_count"] != 2 or target["split_index"] != 0 or not table
                or table["split_count"] != 2 or table["split_index"] != 1):
            notes.append("Shard layout differs from the original two-file target and PLE pairing.")
    for key in ("ple", "draft"):
        component = current[key]
        if not component:
            notes.append(f"No {key} provided. Do not reuse the old {key} by default.")
        elif component["token_order_sha256"] and component["token_order_sha256"] != target["token_order_sha256"]:
            notes.append(f"{key} token order differs. Verify an explicit mapping before use.")
    if previous is not None:
        if previous.get("format") != FORMAT or not isinstance(previous.get("target"), dict):
            raise ValueError("invalid prior inventory format")
        if previous["llama_revision"] != current["llama_revision"]:
            notes.append("llama.cpp revision changed.")
        for role in ("target","ple","draft"):
            before, after = previous[role], current[role]
            if before is None or after is None:
                if before != after:
                    notes.append(f"{role} presence changed.")
                continue
            for key in sorted(after):
                if before[key] != after[key]:
                    notes.append(f"{role}.{key} changed.")
    return notes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--ple", type=Path)
    parser.add_argument("--draft", type=Path)
    parser.add_argument("--revision", required=True, help="full llama.cpp source commit")
    parser.add_argument("--compare", type=Path, help="previous inventory JSON")
    parser.add_argument("--hash-weights", action="store_true", help="also read entire files for SHA-256")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.revision):
        parser.error("use a full lowercase llama.cpp commit ID")
    try:
        result = {"format":FORMAT, "llama_revision":args.revision, "status":"REQUALIFY"}
        for role in ("target", "ple", "draft"):
            path = getattr(args, role)
            result[role] = inspect(path, args.hash_weights) if path else None
        baseline = json.loads(args.compare.read_text()) if args.compare else None
        if args.compare and not isinstance(baseline, dict):
            raise ValueError("expected an inventory object")
        result["review"] = review(result, baseline)
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
