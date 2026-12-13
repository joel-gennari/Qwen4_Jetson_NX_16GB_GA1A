# Round 32 · Python functions on the Jetson

**Short solved 10 of 12 selected tasks. Check task solved the same ten and added 104 seconds.** A separate Short review on six preselected tasks recovered one error. Keep the review available for individual answers. This trial found no benefit from routine planning on these already specified requests.

See the [model comparison](../comparison32/README.md) for other runtimes and the limits of comparing them.

## Results on 32K boost

| Workflow | Solved | Calls | Requests and grading | Solves/hour |
| --- | ---: | ---: | ---: | ---: |
| Short alone | 10/12 | 12 | 184.52 s | 195 |
| Check task then Short | 10/12 | 23 | 288.53 s | 125 |
| Same, adding Short review on the six selected tasks | 11/12 | 29 | 406.71 s | 97 |
| Selected six before review | 5/6 | 12 | 153.40 s | 117 |
| Selected six after review | 6/6 | 18 | 271.58 s | 80 |

The [measured workflows](../../results/2026-12-13/lab-32/summary.json) share calls. Rows must not be added together. The 12-task total with six reviews always uses the reviewed answer where scheduled. No result was selected by grade. All 41 calls used the coding route and showed a reasoning signal. The guard peaked at 51.5 °C with at least 2,195 MiB available. The original process, profile and mapped libraries were unchanged and the idle slot was healthy after the trial.

**What failed**

- **Repeated prime factors, ID 59.** Both ordinary and checked answers removed an odd prime divisor just once. For 27 they returned 9 instead of 3. Both failed 57 of 407 checks. The review removed all repetitions and passed every check. It also rewrote the parentheses function on ID 119 without changing its passing result. Four other reviews returned identical text.
- **Date format, ID 124.** The ordinary answer allowed the wrong field widths on four of 472 cases. The task check asked about zero padding, continued into code and hit its 768-token ceiling. The invalid check blocked the answer. There were no other cutoffs, answer-format failures or worker rejections.

**What the cache saved** — Eleven [valid checks](FIDELITY.md) asked nothing and all eleven confirmed answers matched the ordinary answers byte for byte. They reused only 13 tokens each, 143 of 3,639 input tokens. Reading those prompts took 16.34 seconds after checking versus 18.47 seconds cold. The planning calls alone took 128.78 seconds across all 12 tasks. When a requirement really is missing, see the [earlier experiment with user-supplied decisions](../clarify31/README.md).

## What we measured

We selected 12 of 164 tasks from [OpenAI HumanEval](https://github.com/openai/human-eval/tree/b9453e8f1865df0a0057a1383767caa400acfbcf). This is a **local comparison on selected prompts**. We requested complete functions with [the same limited set of Python operations](prepare.py) and wrote [17,806 independent checks](cases.py). Official HumanEval uses a different harness. Public tasks may have appeared in model training, and this small hand-picked set offers no representative estimate for new programs or repository changes. The unit of success is one function passing every local check.

| HumanEval ID | What the tests exercise | Cases |
| ---: | --- | ---: |
| 18 | Count overlapping substrings, including absent matches | 882 |
| 40 | Zero-sum triples at distinct indices, including repeated values | 3,907 |
| 59 | Largest prime divisor, including powers and semiprimes | 407 |
| 68 | Earliest tied minimum even value, missing results and zero | 782 |
| 109 | Whether a cyclic rotation sorts a permutation | 874 |
| 114 | Minimum sum of a contiguous nonempty slice | 3,907 |
| 119 | Whether either concatenation balances two strings of parentheses | 900 |
| 124 | Exact date layout and month limits, February capped at 29 in all years | 472 |
| 129 | Lexicographic paths on small grids, including revisits | 162 |
| 147 | Count index triples satisfying a modular condition | 42 |
| 154 | Rotated substring matches, including repeated letters | 1,862 |
| 158 | Most distinct letters, with lexical tie-breaking | 3,609 |

The [frozen plan](PLAN.md) uses one user message, no tools and no repair feedback. Ordinary answers and the initial task checks start with prompt reuse disabled. The order alternates by task. A valid check permits a second call with reuse enabled. This answer sees the original user message and, only if asked, a scripted confirmation to follow the requirements as written. The generated plan stays out of the answer prompt. A malformed task check would block that answer. On six preselected tasks we also requested [one separate review](../../chat/answer_check.py) of the confirmed answer. Each workflow has its own result. We never choose the better output by test score.

The live board used stock 32K boost with automatic drafting, standard batching, greedy decoding, seed 1 and the profile's 1.5 presence penalty. We used the [Check task prompt](../../chat/clarification.py) with 256 reasoning tokens within 768 total, Short with 512 within 3,072 for both answers and a Short review with 512 within 2,560. We called the local inference API directly. The browser, network to the board, setup, wake from sleep, human response and manual inspection are outside the timings. Wall time covers model requests from the board. Grading adds Mac sandbox time for every candidate in the workflow, including unchanged answers. Rates are descriptive for one sample per condition.

We read the visible replies as text before [restricted grading](../README.md) on macOS. A plain function or one Python fence can pass. Each case uses fresh arguments, checks for input mutation and requires the expected outer type and equal value. A separate calculation agreed on all 17,806 expected results, using a local comparison such as enumeration of short walks versus choosing the smallest neighbor of 1. Finite tests can miss bugs. There is no complexity guarantee, and the worker can reject code that depends on unlisted builtins or methods. Local tests and reasoning text never enter the prompts. No reasoning was saved.

## Replay the recorded grades

Run from the repository root with Python 3.10 or later. The public replay uses [measurements and grade counts](../../results/2026-12-13/lab-32/run.json). It requires no model, generated functions or downloaded dataset.

```sh
out=results/2026-12-13/lab-32
shasum -a 256 -c "$out/frozen.sha256"
python3 -B -m unittest discover -s quality/public32
python3 -B -m quality.public32.report | diff - "$out/summary.json"
```

## Repeat with a new private run

The [upstream MIT license](https://github.com/openai/human-eval/blob/b9453e8f1865df0a0057a1383767caa400acfbcf/LICENSE) accompanies the data in private storage. Download only the archive and notice. Never execute downloaded solutions, tests or scripts. The [preparer](prepare.py) verifies the archive hash and selects only user-facing text and IDs. Keep the archive, prompts, raw outputs and original logs outside the repository.

```sh
umask 077
work=$(mktemp -d)
base=https://raw.githubusercontent.com/openai/human-eval/b9453e8f1865df0a0057a1383767caa400acfbcf
curl -fsSL "$base/LICENSE" -o "$work/LICENSE"
curl -fsSL "$base/data/HumanEval.jsonl.gz" -o "$work/HumanEval.jsonl.gz"
python3 -B -m quality.public32.prepare "$work/HumanEval.jsonl.gz" > "$work/tasks.json"
cp quality/public32/client.py quality/review27/run quality/clarify31/issues.py chat/clarification.py chat/answer_check.py "$work/"
cp quality/clarify31/client.py "$work/short.py"
cp quality/review27/client.py "$work/transport.py"
```

Follow [preflight and guard rules](../../AGENTS.md#run-jetson-experiments-safely). Verify the original process, profile, loaded library hashes, idle slot, free memory, temperature, lock and lack of active clients before testing. Transfer only the notice, prepared tasks and local driver files to a new private directory under the runtime. The Round 31 client supplies the transport wrapper and imports its issues module. This experiment reads tasks only from the pinned JSON. Hash those files on the source host, with paths relative to the runtime root, and install the digest list as `manifest` in that directory. Run from the Jetson runtime root with `d` set to that relative directory name.

```sh
umask 077
sha256sum -c "$d/manifest" && nohup bash "$d/run" > "$d/dispatch" 2>&1 </dev/null &
```

Verify the dispatch log, exit zero, guard readings, profile, process, library mappings, health, idle slot and released lock. Copy only `exit`, `guard.csv`, `rows.jsonl` and `answers.private` back into the private work directory alongside `tasks.json`. Inspect **every** response before grading. Use the following only after that review with the Mac sandbox available. Keep the new results separate from historical evidence.

```sh
python3 -B -m quality.public32.report --reviewed "$work" > "$work/run.json"
python3 -B -c 'import json, sys
from quality.public32.report import report
print(json.dumps(report(json.load(sys.stdin)), indent=2))' < "$work/run.json"
```
