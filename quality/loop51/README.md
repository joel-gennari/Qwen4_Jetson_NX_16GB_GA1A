# Repeatable headless evaluation

A single workstation command runs paired trials against an idle Jetson. The driver transfers small batches over SSH and the device calls its own loopback API. Cline, the browser, cloud inference and a second model are unnecessary. A complete campaign can occupy the single slot for hours. Reserve an idle service first. Each batch uses the [existing guard](../decomp45/run), checks profile, libraries and the same server process before and after, and leaves the runtime settings alone.

## Round 51 results · 14–15 December 2026

The clearest improvement came from letting the model choose a calculation and passing validated arguments to deterministic code. On **12 fresh synthetic problems** direct answers scored **1/12**, guidance alone **2/12** and tool-assisted answers **9/12**. All three failed tool requests were invalid. The calculation command is opt-in. Browser guidance alone cannot reproduce this result.

### Repeated development comparisons

We ran six passes per suite on the same [seeded samples](../bench51/README.md). All 150 development requests matched their intended domain. Each row shows strict first answers. The [policy numbers](policies.py) indicate alternative checks within the selected domain. The last two attempts in each suite failed to improve the best eligible score, so the seventh was unnecessary. The [full measurements](../../results/2026-12-14/lab-51/summary.json) include per-task grades, routing, gains, losses, token counts and time.

| Sample | Direct | Full profile | 0 | 1 | 2 | 3 | Separate confirmation, direct → selected |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| HumanEval+ /30 | 14 | 23 | 26 | 23 | 20 | 21 | 5 → 9 /10 with 0, rejected |
| MBPP+ /30 | 6 | 2 | 21 | 18 | 20 | 16 | 1 → 6 /10 with 0, retained |
| GSM8K /50 | 49 | 48 | 47 | 47 | 48 | 47 | Direct won. No confirmation used. |
| IFEval /40 | 33 | 35 | 34 | 37 | 31 | 35 | 7 → 6 /10 with 1, rejected |

- **Code delivery.** HumanEval candidate 0 gained 13 strict passes and lost one in development. Functional results including correct fenced code stayed at 26/30 and fell from 10 to 9 on confirmation. MBPP candidate 0 gained 15 strict passes and lost none. The functional totals stayed at 21/30 and 6/10, respectively. Use its short reminder automatically for prose function requests. Treat these as gains in usable delivery. The Python checks are local subsets with bounded resources. Both confirmation samples matched the correct domain on all ten tasks.
- **Maths and constraints.** Keep ordinary arithmetic direct. On IFEval the checklist gained four and lost none in development but lost one in confirmation. Only 4/10 confirmation questions matched the constraint rules. Six stayed general. One cutoff each in direct, 2 and 3 counted as misses on development. Keep both full profiles available by command.
- **Transfer.** On ten additional HumanEval functions the longer full specialist scored 6/10 against 8/10 direct. Including correct fenced code, the comparison was 8 against 9. Keep supplied signatures direct. A separate plan and a separate review each scored 9/10 as delivered. Both fixed the same wrapper failure and neither added a working function. Each cost 20 calls versus 10 direct. [Upgrade evidence](../../results/2026-12-14/lab-51/transfer.json) freezes the control for [future models](../../portability/HARNESSES.md).
- **Productivity.** On MBPP development direct and candidate 0 yielded 95 and 361 strict solves per hour of model requests, respectively. Including correct fenced answers gives 333 and 361. The corresponding HumanEval direct and 0 rates were 188 and 352 strict, 349 and 352 including wrappers. These rates exclude offline grading, setup and transfer overhead. This was a correctness study with one response per condition, so the timing differences are descriptive. Use repository tasks to measure actual verified fixes per hour.

### Calculations and the Opus replay

The initial six synthetic cases scored 1 direct, 4 guided and 3 assisted. Accepting exact list copies and single-character label arrays after validation recovered two previously rejected calls in an offline replay. The 5/6 rescore reused the same model outputs. On the separate 12 cases, direct and guided both solved 1/4 optimisation and 0/4 exact text. Guidance added one maths solve. Across both screens optimisation and exact text each improved from 1/6 to 2/6 with guidance, with no loss in the fresh totals. Enable both provisionally under the [predeclared rule](PLAN.md). This is weak evidence for guidance alone. The tool solved 4/4 optimisation, 3/4 exact text and 2/4 maths on the fresh cases.

| Previously used challenge | Opus 5 Medium | GA1A direct | Automatic | Full specialist | With tool |
| --- | --- | --- | --- | --- | --- |
| Combinatorial counting | Pass | Miss | Miss | Miss | Pass |
| Minimum-cost journey | Pass | Miss | Miss | Miss | Pass |
| Conditional probability | Pass | Miss | Miss | Miss | Miss |
| Character extraction | Pass | Miss | Cutoff | Cutoff | Pass |
| Repeated-letter lengths | Miss | Miss | Miss | Miss | Pass |

All GA1A arms used Full thinking, one response and no Check task or answer review. Automatic selected optimisation twice, exact text twice and general once for probability. The full profiles also applied maths. The assisted arm used five valid calls, one of which gave the wrong probability. [Stored Opus responses](../quiz48/README.md) came from an earlier search that stopped at its first error. The calculator operations were designed with these categories in mind. Equal totals here do not imply equal model ability. Use new problems to validate any extension.

[Calculation evidence](../../results/2026-12-14/lab-51/calculations.json) covers all three screens. Across the entire study, 111 guarded batches made 1,084 calls, generating 524,865 tokens in 16,399.84 summed request seconds. Peak temperature was 49.156 °C and minimum available RAM was 2,172 MiB. All calls used the coding route with a thinking signal and zero cached tokens. The original 32K boost process remained healthy. We made no changes to the weights or serving profile.

## Before running

1. Read the [plan](PLAN.md), [device procedure](../../AGENTS.md#run-jetson-experiments-safely) and [privacy rules](../../PRIVACY.md). Prepare the [four verified archives and pinned Google scorer](../STANDARD_BENCHMARKS.md) outside Git. Use the installation's SSH alias `jetson`. Keep the raw model port bound to loopback.
2. Set `D` to the directory holding the four input files. Set `GOOGLE` to the Google Research root. Its `.venv/bin/python` needs the [scoring dependencies](../STANDARD_BENCHMARKS.md#run-and-grade) and `nltk_data/punkt_tab` installed via the NLTK downloader using `$GOOGLE/nltk_data` as the data directory.
3. Create a private run directory on the workstation. This example uses Bash from the repository root. Keep this directory to resume interrupted sessions. The interpreter hash comes from the [published WASI build](https://github.com/vmware-labs/webassembly-language-runtimes/releases/tag/python%2F3.12.0%2B20231211-040d5a6).

```bash
umask 077
W=$(mktemp -d)
echo "$W"
python3 -m venv "$W/venv"
"$W/venv/bin/python" -m pip install wasmtime==51.0.0
curl -fsSL https://github.com/vmware-labs/webassembly-language-runtimes/releases/download/python%2F3.12.0%2B20231211-040d5a6/python-3.12.0.wasm -o "$W/python-3.12.0.wasm"
```

## Run

```bash
"$W/venv/bin/python" -B -u -m quality.loop51.campaign \
  --work "$W/trial" --data "$D" --wasm "$W/python-3.12.0.wasm" --google "$GOOGLE"
```

Append `--suite humaneval`, `--suite mbpp`, `--suite gsm8k` or `--suite ifeval` to run a single family. Results and progress go to the terminal. A policy writes a private summary after all its batches complete. Never pipe responses to an interpreter.

- [Sampling](../bench51/README.md) uses one fixed development set per suite. The first 30 HumanEval tasks exclude all IDs used in Round 32. The router sees only the user request. Four routes distinguish supplied signatures, functions described in prose, arithmetic problems and constrained responses. [Policies](policies.py) vary the instructions within the selected domain.
- Each request uses a fresh prompt, Short thinking and one answer. The first pass is direct. Compare the full guidance and successively different checks. Stop on a perfect score, otherwise run six passes and try a seventh if either of the last two improved the best score. Break ties in favour of earlier passes. The confirmation prompts are separate. The runner records a recommendation and never edits the production client.
- The [batch ledger](batch.py) stores an opaque remote directory name per group of up to ten. Repeating the command with identical settings reuses completed batches and rejoins an existing running batch. After disconnecting, the **current batch only** continues on the Jetson. An invalid hash, changed prompt, guard failure or incomplete exit stops collection. Inspect the original private dispatch and telemetry before starting a separate run. A failed batch is never silently counted or retried.
- [Aggregate export](evidence.py) runs after all four decisions. Use `python3 -B -m quality.loop51.evidence "$W/trial" "$W/summary.json"`. Review the result and the release audit before sharing. Keep private inputs, raw replies, paths and logs outside Git.

## What is scored

[Code grader](virtual.py) · Only inside a fresh [Wasmtime](https://github.com/bytecodealliance/wasmtime-py) guest, Python 3.12 runs one solution on the public test arguments. The guest receives no filesystem directories, host environment, network access, grading labels or reference code with the candidate. Each instance has a 160 MiB memory limit, four billion fuel units and a 1 MiB output limit. The independent reference runs in another guest. A resource limit or failed call is a miss. The local comparison checks typed return values, preserves tuple/list distinctions, accepts numeric equality and uses the supplied absolute tolerance. Tests include all base inputs plus the [bounded extended selection](PLAN.md#grading-and-activation-controls). A single fenced working function fails strict delivery and counts toward the supplementary functional score. Never report this subset as official EvalPlus.

[Text grading](../bench51/score.py) · GSM8K checks the numeric value on the required final line and records parse failures separately. IFEval uses the official strict prompt result. All cutoffs fail. Selected subsets are development measurements, regardless of which scorer was used.

## Calculation controls

Run `python3 -B -m quality.loop51.compare "$W/check"` separately on an idle server to test the six synthetic examples. The two text arms and the [bounded calculator](../calculation51/README.md) are scored separately. Use `--fresh` with `"$W/fresh"` for the twelve additional examples. Use `--final` with `"$W/final"` only for the five original challenges with Full thinking. After the [upgrade comparison](../../portability/HARNESSES.md) in `"$W/transfer"`, run `python3 -B -m quality.loop51.calculations "$W" "$W/calculations.json"` to summarise the study. The initial parser replay is specific to the original run. The tool condition gives the model one chance to specify an operation. A wrong or unsupported call fails. No best-of selection or generated Python execution is involved in this comparison.
