"""Read data only. Never use downloaded solutions, tests or code as a program."""
import gzip
import hashlib
import json
from pathlib import Path
import sys

SOURCE = "b796127e635a67f93fb35c04f4cb03cf06f38c8072ee7cee8833d7bee06979ef"
NAMES = {
    18: "how_many_times", 40: "triples_sum_to_zero", 59: "largest_prime_factor",
    68: "pluck", 109: "move_one_ball", 114: "minSubArraySum", 119: "match_parens",
    124: "valid_date", 129: "minPath", 147: "get_max_triples", 154: "cycpattern_check",
    158: "find_max",
}
RULES = """Implement the Python function described below. Return only the complete function definition. No imports, tests, decorators or top-level helpers. Do not modify the inputs. Use only these builtins and methods of built-in types.
Builtins: abs all any bool chr dict divmod enumerate filter float frozenset int isinstance len list map max min next ord pow range reversed round set slice sorted str sum tuple zip iter
Methods: add append bit_count clear copy count difference discard endswith extend find get index insert intersection isalpha isdigit items join keys lower pop remove reverse setdefault sort split startswith strip union update upper values

"""


def prompts(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE:
        raise ValueError("Unrecognized archive")
    data = [json.loads(line) for line in gzip.decompress(raw).splitlines()]
    result = []
    for index, name in NAMES.items():
        row = data[index]
        if row["task_id"] != f"HumanEval/{index}" or row["entry_point"] != name:
            raise ValueError("Unexpected problem")
        result.append(dict(id=index, prompt=RULES + row["prompt"].strip()))
    return result


if __name__ == "__main__":
    print(json.dumps(prompts(Path(sys.argv[1])), indent=2))
