# Round 51 · Data-only calculation trial

This optional lab step asks Qwen4 to translate a question into one small calculation. A fixed Python function performs the calculation. The model never supplies Python, executable commands or regular expressions. The [browser calculator](../../chat/README.md#calculator) and CLI use this module. The raw model server remains unchanged.

## Try one question

With the [SSH tunnel](../../SETUP.md#one-computer-over-ssh) connected to an idle 32K server, run from the repository root.

```sh
printf '%s\n' 'What is the exact value of 15 times 3/4 plus 5/8? Give a reduced fraction.' | python3 -B -m quality.calculation51.solve
```

The local selector accepts maths, combinatorial optimisation and exact text tasks. Choose explicitly with `/math`, `/algorithm` or `/exact-text` when needed. A complete [single-machine schedule](#single-machine-scheduling) runs locally without inference. For other operations the CLI asks Qwen4 once with Full thinking. Inspect the chosen operation on stderr before relying on the result on stdout. A valid call may use the wrong values. Unsupported or incomplete operations stop without an answer.

## Load one operation

When you know the operation, put its lowercase name after `/calculate` in the [browser](../../chat/README.md#calculator), [Cline or the GA1A API](../../chat/CLINE.md#standalone-calculations).

```text
/calculate @runs Count the lengths of consecutive runs of A in "ABAA".
```

The result is `1,2`. On the CLI, start with the selector itself.

```sh
printf '%s\n' '@calc What is 8 divided by 6 as a reduced fraction?' | python3 -B -m quality.calculation51.solve
```

Choose one of `@calc`, `@observe`, `@stride`, `@runs`, `@tour`, `@subsets` or `@schedule`. Keep the complete question after the selector. Use the [scheduling wording](#single-machine-scheduling) for `@schedule`. A second selector or slash command immediately after the selector, an unknown name or a missing required reference stops the request before inference.

For model calls, GA1A removes the selector and supplies the question, just the selected operation’s instructions and any matching input references. It rejects a different operation, a skip or invalid arguments without trying again. The selector controls the operation only. Check the chosen source and arguments yourself. Omit the selector to restore the full applicable menu.

For `@stride` and `@runs`, the solver binds an exact copy of one available input to its source reference and shows that reference in the result. A changed string or unknown reference fails. The ordinary menu and the strict grader still require the reference. See the [Jetson comparison and replay](../loading78/README.md).

## Call sequence

These steps describe model-assisted calculations. The [schedule](#single-machine-scheduling) bypasses generation in the solver.

1. Send `calculator.prompt(question)` to the model as one user message with normal thinking enabled. Record whether a thinking signal was seen. Never store the reasoning.
2. Only after a normal stop, pass the original question and the complete visible reply to `calculator.run(question, reply)`. A successful call returns the plain result. A skipped, malformed, unsupported or oversized request returns `None`. Reject incomplete responses before parsing. Never accept one JSON fragment picked from a longer answer.
3. Score this result as a **tool-assisted answer**. Report invalid calls and failures. Keep direct, specialist and tool-assisted grades separate. Do not take the best of several attempts. A valid calculation may still misrepresent the problem.

Only [calculator.py](calculator.py) is required on the inference client. [examples.py](examples.py) contains local test expectations and must stay on the grading host. Use the [predeclared plan](../loop51/PLAN.md) for live work.

## Supported operations

| JSON op | Inputs and result |
| --- | --- |
| `stride` | Read from a text reference at a one-based start and positive stride through the end. |
| `runs` | Return the lengths of all maximal runs of one character in the referenced text, separated by commas. |
| `subsets` | Count unordered sets of indices with the requested size and sum, allowing any spacing or enforcing nonadjacency along a line or cycle. At most 24 values, absolute values summing to at most 4,096 and 65,536 retained states per layer. |
| `tour` | Find the minimum total cost of a Hamiltonian cycle from a square, directed integer cost matrix of order 2 to 13. Row and column ordering must agree. |
| `observe` | Given a uniform hidden subset and an independent uniform choice among up to eight scan orders, condition on the first visible labels. Return the reduced probability that a queried label was hidden. Up to 16 distinct, single-character labels. |
| `calc` | Exact rational arithmetic with ordinary decimal or integer literals, parentheses and the four basic operations. Up to 96 tokens, 256 characters and 256-bit intermediate numerators and denominators. Optional decimal output requires an exact terminating representation within 24 places. |
| `schedule` | [Single-machine scheduling](#single-machine-scheduling) from the original job list. Return a JSON array of completion minutes in alphabetical job order. |

The parser exposes up to eight references per kind. T references identify unbroken ASCII letters and digits of length 12 or more, plus shorter double-quoted tokens. The longest comes first. V references identify integer lists. M references identify blocks of consecutive integer rows with optional single-letter row labels. Confirm that the selected reference actually corresponds to the requested data. Only the original question supplies T, V and M values. A copied integer vector is accepted only if it exactly matches one extracted from the question. A population may also be given as an array of single-character labels. Set accept_lists=False in run() to reproduce the original stricter parser. The model supplies arithmetic expressions, labels and constraints.

Questions are limited to 16,384 characters and JSON replies and results to 2,048 characters. The parser rejects extra or duplicate keys, unsupported numeric syntax, invalid dimensions, zero divisors and impossible observations. No retries, file access, network operations or code execution occur inside the calculator.

## Single-machine scheduling

Use this wording with your own job rows. In the browser or editor, start the request with `/calculate`. For the CLI, supply the question alone.

```text
One machine runs one job at a time, without preemption.
When free, take the shortest available job, breaking ties by alphabetically earliest name.
Jobs are (name, arrival minute, duration): (A,0,7), (B,2,3), (C,4,2).
Give completion minutes in alphabetical job order. Return only a JSON array of integers.
```

The solver constructs the call locally after validating the entire question. The single supported call is `{"op":"schedule","jobs":"J1","policy":"shortest","tie_break":"name"}`. The browser and editor show the original rows under `J1`. The machine finishes A at minute 7, C at 9 and B at 12. The result in A, B, C order is `[7,12,9]`. A job arriving at the previous job’s finish is immediately eligible. If the machine is idle, it waits for the next arrival.

Supply 1–64 jobs. Each unique name has 1–8 uppercase ASCII letters. Arrival and duration each use up to eight decimal digits. Arrival may be zero and duration must be positive. An explicit alphabetical list such as `A,B,C` can replace `alphabetical job`. The final JSON sentence is optional. The parser checks the entire request and rejects extra rules, missing tie instructions, incomplete rows or job values copied into the call. Specify the tie rule before resubmitting.

## Verify offline

Run `python3 -B -m unittest discover -s quality/calculation51` from the source checkout. The tests compare the subset and route algorithms against exhaustive searches on small independent examples and check exact arithmetic, probability, text operations and rejected requests. These tests establish calculator behavior only. They do not demonstrate that Qwen4 chooses correct parameters. Omit the calculation step to revert the trial.
