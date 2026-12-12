"""Exploratory prompt experiment on the four existing tasks, separate from the speed gate."""
import json
from bench import generate
from coding import TASKS, syntax

SUFFIX = ("\nReturn a single short Python code block. No prose or comments. "
          "Keep any requested docstring to one line. Put each requested assert after the function.")

if __name__ == '__main__':
    for label, prompt, limit, expected in TASKS:
        row = generate(8094, (label, prompt + SUFFIX, limit, expected), 0)
        row["syntax"] = syntax(row["answer"])
        print(json.dumps(row), flush=True)
