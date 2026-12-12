"""Separate, longer check for candidate launch profiles. Do not execute generated text."""
from bench import CASES, generate
import argparse
import json

ADDITIONAL = [
    ("tradeoffs", "In about 160 words explain to a gardener in Sydney why a tomato plant might produce lots of leaves but no fruit. Give three different causes, how to distinguish them and an action for each. Do not use a table.", 512, None),
    ("intervals", "Write a Python function merge_intervals(intervals) for sorted or unsorted lists of closed integer pairs. Merge touching endpoints, preserve gaps, handle empty input and do not mutate the input. Include three assert statements. Return just the Python code.", 512, None),
    ("extract", "Extract only paid invoice numbers from this message. Invoice 105 is unpaid, 106 was paid on Friday, 107 was cancelled, 108 has been paid. Return only a JSON array of integers.", 128, [106, 108]),
]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8094)
    args = parser.parse_args()
    for repeat in range(2):
        for case in [(name, prompt, 512, expected) for name, prompt, _, expected in CASES] + ADDITIONAL:
            print(json.dumps(generate(args.port, case, repeat)), flush=True)
