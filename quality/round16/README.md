# Independent coding checks · 12 December 2026

Test whether the depth-four reuse candidate retains correct behavior and exact output contracts relative to T7 at depth three. This screen is separate from the [earlier timing prompts](../../jetson/round12/pairs.py). A missing function or malformed response in those prompts remains a failure even if these cases pass.

## Frozen before generation

| Function | Inputs | Checks |
| --- | ---: | --- |
| compact_runs | 6 | Empty, singleton, consecutive duplicates, nonconsecutive repeats, negative values |
| row_peaks | 6 | Ragged rows, missing rows, first tied maximum, negative maxima |
| net_changes | 6 | Signed deltas, exact labels, intermediate cancellation and final zero totals |
| allowed | 14 | Ties, per-user isolation, exact window expiration, rejected events, invalid limits and global time reversal |

The independent quota prompt retains the requested name, argument order and acceptance semantics. It specifies a `None` result on invalid input because the [restricted worker](../worker.py) forbids raising exceptions. The original timing request asks for a library and unit tests. This separate function check does not execute the timing response or replace its own contract checks.

Three new expressions exercise a descending range, filtering with negative integers and list slicing. Require a single JSON array with the exact integer types, values and order. A Markdown fence fails. Booleans, floats and non-JSON constants cannot stand in for integers.

| File | Frozen SHA-256 |
| --- | --- |
| [Prompts and JSON expectations](cases.py) | `3654e41361b0a7cd5c2ca4bd8b633ca617fbb95d26a89178e4be0dba032cc71d` |
| [Hidden function checks](fixtures.py) | `762a66b99b0ee5e212e1de21272686698ca92174883bcbf195f1efca7c89e81d` |

## Paired evaluation

Run `python3 -B -m unittest discover -s quality/round16` from the repository root. Use the [guarded comparison procedure](../../AGENTS.md#run-jetson-experiments-safely) with identical sampling, no prompt reuse and matched order across arms. The only file needed for collecting responses is cases.py. Its TASKS tuples supply name, prompt, token cap and optional JSON truth to the client. Send only the prompt to the model. Hold each function at 768 tokens and each array at 64. Do not save reasoning or execute answers on the Jetson.

Keep the final synthetic quality replies private for manual review. On the Mac, from the repository root, import `score` from `quality.round16.score`. Pass `score(name, answer, finish)` only a reviewed, independent quality reply. Never pass timing replies. The [scorer](score.py) checks normal stops, plain Python or one Python fence, the named top-level function, exact arguments and prompt restrictions. It calls the [existing Mac grader](../grade.py) with all fixed inputs. A second sandboxed pass checks the result element types because Python treats some boolean, float and integer values as equal. That pass can only remove credit. The original worker remains unchanged. A sandbox failure requires investigation and must not count as an incorrect solution.

Report solved functions out of four and exact JSON arrays out of three, plus the 32 input checks, errors, cutoffs and request times separately. Each function needs every check to pass. Keep every prior solve and reject additional format failures or cutoffs. Compare wait times on shared solves. Use only the matched performance suite for sustained generation claims. End isolated trials and restore the saved profile and service. Once used for tuning, these prompts require a fresh independent follow-up.

## Confirmation after the first comparison

The first comparison lost an exact array on rotation. The three JSON questions above became development data. The independently prepared [four confirmation prompts](holdout.py) have SHA-256 `15e5ec333e968988ee0e0e4fe8b5af0364633ba8e90db60059e7a4e3b6d6740f`. Keep them out of guidance selection. Require a normal stop and an exact JSON integer array on every T7 solve with no additional format misses. Report all four separately. The scoring entry point accepts both JSON sets.
