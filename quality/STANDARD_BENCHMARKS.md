# Standard benchmarks for the Jetson

**Start with IFEval.** It tests whether the delivered text follows verifiable instructions. We can use the installed Qwen4 weights and score text without running generated code. For coding ability, prioritize HumanEval+ once isolated grading is available. Use [our project edits](projects39/README.md) alongside these suites to test repository context and clarification.

On 14 December 2026 we fetched the four files below, checked their hashes, parsed all rows and verified unique IDs or questions. We prepared all 541 IFEval prompts without grading metadata. A dry run with placeholder text produced 541 rows each from the strict and loose scorers. **No model has been scored on the full suites here.**

| Pinned input | Size | Primary result |
| --- | ---: | --- |
| [Google IFEval](https://github.com/google-research/google-research/tree/4f8b1d34ffe4f6440b4ed5a14af16b22699e8546/instruction_following_eval) | 541 prompts, 834 instructions | Strict prompt accuracy. Report strict instruction accuracy and loose scores separately. |
| [HumanEval+ v0.1.10](https://github.com/evalplus/humanevalplus_release/releases/tag/v0.1.10) | 164 Python functions | Base and extended pass@1 on the same solution per task. |
| [MBPP+ v0.2.0](https://github.com/evalplus/mbppplus_release/releases/tag/v0.2.0) | 378 Python tasks | Same paired checks on a second coding set. |
| [OpenAI GSM8K](https://github.com/openai/grade-school-math/tree/3101c7d5072418e28b9008a6636bde82a006892c) | 1,319 test questions | Exact numeric accuracy. Freeze the prompt and final-number parser. Count unparseable outputs as failures. |

## Download and verify

Run in Bash from the source root. The private temporary directory holds public source data, including reference answers in the coding and maths files. Keep these on the grading host. Only IFEval has a GA1A adapter here. Review the upstream licenses before redistributing data.

```bash
umask 077
work=$(mktemp -d)
echo "$work"
(
set -eu
cd "$work"
curl -fsSL https://raw.githubusercontent.com/google-research/google-research/4f8b1d34ffe4f6440b4ed5a14af16b22699e8546/instruction_following_eval/data/input_data.jsonl -o ifeval.jsonl
curl -fsSL https://raw.githubusercontent.com/openai/grade-school-math/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/data/test.jsonl -o gsm8k.jsonl
curl -fsSL https://github.com/evalplus/humanevalplus_release/releases/download/v0.1.10/HumanEvalPlus.jsonl.gz -o HumanEvalPlus.jsonl.gz
curl -fsSL https://github.com/evalplus/mbppplus_release/releases/download/v0.2.0/MbppPlus.jsonl.gz -o MbppPlus.jsonl.gz
shasum -a 256 -c - <<'SUMS'
3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14  gsm8k.jsonl
67ffeee0fcb87c317c5b08a2de85557b4a7e96ada6178aa645b4954fe4b53d49  ifeval.jsonl
272720b90ac375502c8ed23cd791c2a93dfb22a911641a494da74a426c09f101  HumanEvalPlus.jsonl.gz
af43697e8791c4c149bdfd6b489d8b5412507551ac20e28a439f650b8225db63  MbppPlus.jsonl.gz
SUMS
)
```

## Prepare IFEval

Use the same shell. The [offline adapter](ifeval.py) rejects a different input hash. It creates **34** private batches of at most 16 prompts. Preparation makes no model requests.

```sh
python3 -B -m quality.ifeval prepare "$work/ifeval.jsonl" "$work/direct"
```

The [client](decomp45/client.py) sends each original prompt once over loopback to `/v1/chat/completions` on the existing boost service. It uses greedy decoding, seed 1, the coding route, no prompt cache, Full thinking (1,536 within 3,072 total) and no tools. It records the reasoning flag and keeps final responses private. This is the direct baseline on the GA1A engine. It leaves Check task and review out of the first measurement.

## Run and grade

1. Reserve an idle Jetson. Follow the [device checks](../AGENTS.md#run-jetson-experiments-safely) and [guarded procedure](decomp45/README.md#reproduce-the-comparison). Run one batch at a time. Allow an extended session for 541 calls. Never interrupt an existing job.
2. Transfer only one prepared batch to a new owner-only directory under the runtime. The following example launches the first batch from the Mac. Keep the printed directory name for recovery.

```sh
batch="$work/direct/batch-00"
remote=$(ssh jetson 'cd ~/qwen4 && umask 077 && mktemp -d ifeval-XXXXXXXX') &&
  echo "$remote" &&
  scp -qr "$batch/." "jetson:qwen4/$remote/" &&
  ssh jetson "cd ~/qwen4 && (nohup bash $remote/run >$remote/dispatch 2>&1 </dev/null &)"
```

3. Inspect the dispatch log and guard. Wait for exit zero and verify the same profile, process, loaded libraries, health, idle slot and released lock. Retrieve `exit`, `guard.csv`, `rows.jsonl` and `answers.private` into the corresponding local batch. If any batch fails, retain its evidence privately and document the interruption. Keep the entire denominator. Never rerun a completed answer to replace a miss.
4. After all 34 batches complete, export from the source root. The adapter checks guard limits, request and answer hashes, route, budget, thinking signal and batch completeness. It preserves whitespace and truncated text, reports cutoffs separately and refuses to overwrite an export.

```sh
python3 -B -m quality.ifeval export "$work/ifeval.jsonl" "$work/direct"
```

5. In a separate checkout of [Google Research at the pinned revision](https://github.com/google-research/google-research/tree/4f8b1d34ffe4f6440b4ed5a14af16b22699e8546/instruction_following_eval), use an isolated Python environment. The module named `absl` comes from the `absl-py` package. From that checkout's root, use [Google’s scorer](https://github.com/google-research/google-research/blob/4f8b1d34ffe4f6440b4ed5a14af16b22699e8546/instruction_following_eval/evaluation_main.py). These are the versions used for the dry run.

```sh
python3 -m pip install absl-py==2.5.1 langdetect==1.0.9 nltk==3.10.4 immutabledict==4.3.1
export NLTK_DATA="$work/nltk_data"
python3 -m nltk.downloader -d "$NLTK_DATA" punkt_tab
mkdir "$work/graded"
python3 -m instruction_following_eval.evaluation_main \
  --input_data="$work/ifeval.jsonl" \
  --input_response_data="$work/direct/responses.jsonl" \
  --output_dir="$work/graded"
```

## Compare workflows

Freeze the second workflow before seeing grades. Use the same original text, seed, budgets and context rules. Score the GA1A first answer and any separate review independently. No supplied answers, tools, project memory or simulated user hints. An unanswered clarification counts as a miss. Track changes in both directions, extra calls, elapsed time, cutoffs and formatting failures. A higher instruction score alone cannot establish better code or visual design.

**Code evaluation requires a separate environment.** [EvalPlus](https://github.com/evalplus/evalplus/tree/26d6d00bb1fd0fa37f39c99d5290da67891d1c5e) executes candidate code. Use a disposable, isolated grader with no credentials, network or host files and with resource limits. Keep it off the Mac and serving Jetson. Our [restricted local grader](README.md) supports only reviewed synthetic functions and cannot reproduce the official suite. Use one solution per task, record any extraction rules and score the same solution against base and extended tests.

[Round 32](public32/README.md) used 12 HumanEval IDs with additional restrictions and custom checks. Report the full 164 and a separately labelled breakdown of the other 152. Public questions may have appeared in training. Keep the five [selected Opus challenges](quiz48/README.md) separate from all standard scores.
