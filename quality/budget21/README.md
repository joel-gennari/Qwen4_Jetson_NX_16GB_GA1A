# How much reasoning does a failing function need?

[Comparison plan](PLAN.md) · [Fresh project scores](../../results/2026-12-13/lab-21/summary.json) · [Layer and expert selection](../loop20/placement.md)

**Keep 512 for targeted repairs.** The smaller cap saved time but failed to retain two prior solutions. Use 256 only as an explicit latency choice. First attempts stay fast. Review each proposed patch and rerun independent tests.

## Fresh multi-file comparison

The model first tried [12 new synthetic projects](cases.py) with two Python modules and a fixed caller. Each component had two public tests and eight independent checks. Nine projects passed. Of the three misses, two showed visible failures. The third counted an extra minute after the last reading, which neither example caught. Only the visible failures qualified for another attempt. One project had two incorrect modules, but only the second failed a visible check. The other project included an unwanted copy of the caller, so both modules needed replacement.

| Strategy | Projects solved | Corrections passing all module checks | Model + grading | Extra time per additional solve |
| --- | ---: | ---: | ---: | ---: |
| First patch | 9/12 | — | 63.33 s | — |
| One Off correction | 9/12 | 2/3 | 74.22 s | — |
| One 256-token correction | 10/12 | 2/3 | 93.87 s | 30.53 s |
| One 512-token correction | 10/12 | 3/3 | 102.12 s | 38.79 s |

**256 saved 21% of the extra repair time and 8% overall.** Both reasoning budgets recovered the timer project, whose initial reply broke the format rule. The smaller budget missed the overlapping-view calculation. Both budgets left a hidden bug in the first module that tracks the longest line. The 512 fix for the second module therefore earned no extra project credit. All three correction strategies cleared every visible failure. None hit the output limit.

Every credited project passed 30 checks again after saving the functions into temporary module files and reading them back. The [receipts](../../results/2026-12-13/lab-21/verified.jsonl) cover syntax and function integration in the restricted worker. They do not cover a real editor, imports or user review time. All timed calls include failures. Exclude file round-trip diagnostics, transfer, launch and review. These are three eligible repairs across two tickets, with a single project gain. Do not project the savings across a codebase.

## Replay of earlier failures

Only three new functions needed corrections, so we also paired all 12 [previous Short requests](../../results/2026-12-12/lab-19/reasoning/next.jsonl) with [new 256 calls](../../results/2026-12-13/lab-21/history256.jsonl). Both strategies reuse the same 16 first attempts. The 512 measurements were recorded earlier. This is a secondary replay, with known results and separate sessions. Keep it apart from the fresh screen.

| Budget | Corrected functions passing | Complete projects | Model + grading | Seconds per additional project |
| --- | ---: | ---: | ---: | ---: |
| First patch | — | 4/16 | 90.61 s | — |
| 256 | 5/12 | 9/16 | 243.46 s | 30.57 |
| 512 | 8/12 | 11/16 | 331.19 s | 34.37 |

The smaller budget saved 87.72 seconds across the set, with zero cutoffs. It lost the historical alarm count and session expiry ordering. All nine credited projects passed [file checks and three extra caller cases each](../../results/2026-12-13/lab-21/checked256.jsonl). One public pass still missed an independent case.

Would escalating twice help? [Retrospective arithmetic](../../results/2026-12-13/lab-21/history.json) adds the original 512 calls and reassembly costs only where 256 still failed visible tests. That requires seven more requests on six projects. Estimated total **390.83 seconds for 11 solves**, compared with 331.19 seconds for going directly to 512 on first-pass failures. This assumes identical uncached calls using the original failure reports. A revised prompt containing new evidence would require a separate experiment.

## Can layer looping shorten a correction?

[Three matched pairs](../../results/2026-12-13/lab-21/depth.json) repeated every eligible function at 512 with the [12–27 adapter](../loop20/placement.md). All six answers passed the module checks. This measures individual corrections on the same development examples, without joint project credit. Two of the three requests were triggered by a malformed joint reply. The sample is too small to generalize.

| Passes | Estimated non-answer tokens | Total generated | Tokens/s | Requests + grading | Server loads | Fixes/hour with loads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,225 | 1,456 | 15.87 | 98.83 s | 56 s | 69.76 |
| 3 | 1,043 | 1,292 | 8.92 | 156.51 s | 57 s | 50.58 |

Estimated non-answer tokens fell **14.9%**, while generation and grading took **58% longer**. The server exposes the reasoning signal and total token count. We subtracted the number of tokens in each final answer, tokenized again. [Per-pair records](../../results/2026-12-13/lab-21/depth.jsonl) include delimiter overhead and possible tokenization differences in that estimate. These are not exact thinking counts.

- Overlapping views used 514 → 514 estimated non-answer tokens, consistent with exhausting the budget.
- Counter wraparound used 259 → 278.
- Even rounding used 452 → 251, a 44% drop. Request time still increased from 35.77 to 40.64 seconds.

Each pair alternated order and restarted the isolated server, using the same 4K slot, template, IQ1_M weights, LoopCD off and no speculative drafting. The load column sums three starts at one-second resolution. The earlier live 32K boost run with drafting solved the same three functions in 38.64 seconds of model time. This is a separate reference because the runtime differs. Keep boost. No other layer range or expert was modified. A different adapter would need its own comparison.

## Try a supervised correction

Run the tests in your own development environment and review the exact failing function. Start with the [two-example JSON format](../round19/README.md#correct-a-specific-failure). Add a `corrections` field set to 0 for an initial failure. Keep credentials and private code out of examples intended for sharing.

```json
{
  "name": "cartons",
  "parameters": ["count", "size"],
  "spec": "Round the nonnegative item count up to whole cartons. Size is positive.",
  "implementation": "def cartons(count, size):\n    return count // size",
  "examples": [[[7, 3], 3], [[0, 4], 0]],
  "outcomes": ["wrong", "pass"],
  "corrections": 0
}
```

```sh
python3 -B -m quality.budget21.review --budget 512 < "$HOME/review.json"
```

Choose one cap (0, 256 or 512). This [local helper](review.py) prints a decision. It cannot run code, edit files or contact a server.

- **review** returns a single Chat Completions body under `request`. Review it before sending to your own model. Keep the passing partner. Inspect the returned change and retest both functions and their caller.
- **verify** means the two supplied outcomes are both `pass`. Check independent cases before accepting.
- **stop** means at least one failure remains after the correction. Investigate manually. Set `corrections` to 1 and replace the outcomes when reporting that retest. This is a stateless helper and relies on the supplied count. Allowed outcomes are `pass`, `wrong` and `error`.

## Reproduce

The [plan](PLAN.md) fixes the comparison, acceptance rule and limits. Follow the [Jetson safety instructions](../../AGENTS.md#run-jetson-experiments-safely). Keep a fresh private directory on the grading Mac, separate from Git. The [case bank](cases.py) SHA-256 is `7e74c52328e07657ceb0cd98f18ffb273f46620ae70d368a935adcd6d388b978`. Only public request text travels to the board.

From the source checkout, use the following commands in stages. Use a new output directory on any rerun. The `next` and `finish` stages invoke the restricted worker on manually reviewed synthetic code. The other stages only prepare prompts or summarize grades.

```sh
umask 077
root=$(mktemp -d)
out="$root/grades"
python3 -B -m quality.budget21.workflow first >"$root/first.jsonl"
bash quality/budget21/package first "$root/first" "$root/first.jsonl"

# Dispatch first, retrieve, then manually review every answer.
python3 -B -m quality.budget21.workflow next --out "$out" --reviewed "$root" >"$root/next.jsonl"
bash quality/budget21/package next "$root/next" "$root/next.jsonl"

# Dispatch next, retrieve, then manually review every correction.
python3 -B -m quality.budget21.workflow finish --out "$out" --reviewed "$root"
```

For each dispatch, transfer the corresponding package to a fresh private directory under the runtime root. With healthy idle boost, verify the profile, memory, thermal state, lock, active library paths, hashes, disk space and jobs. From the runtime root set `d` to that relative directory and use `nohup bash "$d/live" >"$d/dispatch" 2>&1 </dev/null &`. Check the dispatch log, zero exit, guard readings, restored availability and request counts. Return `answers.private`, `rows.jsonl`, `guard.csv` and `exit` to the corresponding package on the Mac.

For the secondary replay, use archived Round 19 first replies and request records under `$root/archive/lab-19-reasoning-first`. The [history script](history.py) reconstructs the original prompt hashes. Run its `jobs --root "$root"` stage to produce history.jsonl. Package it with stage `next` in `$root/history`, dispatch and retrieve as above. Review every response before using `python3 -B -m quality.budget21.history finish --root "$root" --out "$out" --reviewed`.

For the optional layer comparison, use `python3 -B -m quality.budget21.depth "$root" "$root/depth"` on the three correction reports. It generates the [Round 20 launcher](../loop20/run) with the paired schedule and thinking measurement. Check the generated changes. Use the same private library and adapter digests, [preflight and isolation procedure](../loop20/README.md#reproduce) with the new launcher, requests.json and trial.py. Collect the same evidence plus numbered .load files. Inspect all six answers before `python3 -B -m quality.budget21.depth_report --reviewed PRIVATE_DIRECTORY --out "$out"`.

Replay the aggregate scores without any model, network connection or private replies.

```sh
python3 -B -m quality.budget21.workflow report
python3 -B -m quality.budget21.history report
python3 -B -m quality.budget21.depth_report
```
