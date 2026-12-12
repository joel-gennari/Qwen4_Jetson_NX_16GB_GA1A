"""Single-user coding speed test. Save answers for review, never run generated code."""
import argparse
import ast
import json
import re
from bench import CASES, generate
from validate import ADDITIONAL

TASKS = [
    ("unique", CASES[4][1], 512, None),
    ADDITIONAL[1],
    ("windows", "Write Python window_sums(xs, k) for a list of integers. Return the sums of all consecutive length-k windows in O(n). Raise ValueError for k <= 0. For k larger than the list return []. Include two assertions. Give code only.", 512, None),
    ("groups", "Implement Python group_paths(paths) that takes a list of file names and returns a dictionary mapping each lowercase final extension without its dot to a sorted list of the original names. Use the empty key for names with no extension including '.profile'. Include an example. Only Python code.", 512, None),
]
CONTROLS = [
    ("trace", "In Python, if a = [3,1,4,1,5,9] what is a[-2:0:-2]? Respond with the JSON list only.", 64, [5, 4]),
    ("filter", "Read this Python: xs = range(9); r = [x*x for x in xs if x%3 == 1]. What is r? Return only a JSON array of integers.", 64, [1,16,49]),
    CASES[3],
]
FRESH = [
    ("runs", "Implement run_lengths(text) in Python returning a list of pairs of character and consecutive run length. Empty input gives []. Include two assert examples. Use Python code only.", 512, None),
    ("bisect", "Implement lower_bound(nums, target) in Python without imports. Return the first index with value >= target, or len(nums) if none. Use logarithmic time. Provide assertions including duplicates and empty input. Return Python code only.", 512, None),
]

def syntax(text):
    match = re.search(r'```(?:python|py)?\s*\n(.*?)```', text, re.S)
    try:
        tree = ast.parse((match.group(1) if match else text).strip())
    except SyntaxError:
        return False
    return any(isinstance(node, ast.FunctionDef) for node in tree.body)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=18094)
    p.add_argument("--fresh", action="store_true")
    p.add_argument("--round", type=int, default=0)
    a = p.parse_args()
    coding = TASKS + (FRESH if a.fresh else [])
    for case in coding + CONTROLS:
        row = generate(a.port, case, a.round)
        if case in coding:
            row["syntax"] = syntax(row["answer"])
        print(json.dumps(row), flush=True)
