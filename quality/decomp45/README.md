# Can Qwen4 plan its own coding tasks?

**Qwen4 solved 12 of 20 with its own decomposition, 14 with a Codex plan and 8 without either. Codex itself solved all 20.** Qwen4 got within one project of the externally planned workflow on each set. Its own planning earned all four net gains on the first set. The harder replication showed no net gain, so keep this [optional](#try-the-two-pass-workflow).

## What changed

A separate author wrote [12 projects](tasks.py) and [eight harder projects](holdout.py) with [1,008](cases.py) and [672](holdout_cases.py) checks. Each request included a Python signature, a bug description and caller or configuration context. Half stated the rules explicitly. The other half required reading a supplied convention. All could be answered without user input. The task was to implement **one function**. This tests code returned from supplied excerpts, without repository navigation, patch application or interactive editing.

| Workflow | First 12 | Harder 8 | Total | Explicit | Context | Qwen4 request time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Direct, Short | 5 | 3 | 8/20 | 4/10 | 4/10 | 397 s |
| B · Check task then Short | 5 | 3 | 8/20 | 4/10 | 4/10 | 645 s |
| C · Qwen4 plan → Qwen4 code | 9 | 3 | **12/20** | 7/10 | 5/10 | 734 s |
| D · Codex plan → Qwen4 code | 10 | 4 | **14/20** | 6/10 | 8/10 | 383 s plus Codex planning |
| E · Codex code | 12 | 8 | 20/20 | 10/10 | 10/10 | Codex only |
| F · Direct with 1,024 thinking tokens | 5 | 4 | 9/20 | 3/10 | 6/10 | 642 s |
| H · C then an independent review | 9 | 4 | 13/20 | 7/10 | 6/10 | 1,426 s |

[Paired measurements](../../results/2026-12-14/lab-45/summary.json) include failed attempts. Each project counts once per workflow. The two banks were frozen separately, each before generating its answers. Codex used independent blind planning and coding agents per bank, each receiving a batch of prompts without tests, tools for solving or grades. The same problem, function restrictions and grader apply to both models. The agents' prior training, reasoning budgets and request format differ. No comparable external token usage, dollar cost or end-to-end latency was available. Hardware timing covers Qwen4 only.

### What the comparison tells us

- **B and C do different jobs.** Check task asks for missing decisions and keeps its generated summary out of the solver. It asked only about the kiln index, already implied by the caller. We reiterated the requirements without adding information. The other 19 answers matched A byte for byte. Earlier [interactive gains](../clarify31/README.md) depended on a missing decision.
- **C passed the first screen and failed to replicate.** It gained raffle, poll, ribbon and mosaic without losing an earlier solve. On the harder set it fixed nested transaction rollback but lost a working seam optimiser. Its plan described nested seams yet left their inner score out of the recurrence. The code copied that mistake. Direct and self-planned runs achieved 72.1 and 58.8 complete fixes per measured hour including restricted grading. Extra time can be worthwhile for a particular problem even when throughput falls.
- **Plan quality matters, and implementation still fails.** Moving from C to D gained relay, roster and kiln but lost mosaic. The Codex mosaic plan correctly excluded a final color matching the first. Qwen4 selected exactly that forbidden match. In crate, both planners flagged overweight crates, yet one implementation let impossible prefixes participate in later splits and the other used the wrong index for the singleton surcharge. A correct specification alone cannot guarantee a correct program.
- **Beware partial scores.** C passed 1,388 checks and D passed 1,371. D completed more projects. Even an answer passing 82/84 still failed the contract. Every C plan exceeded the requested 100 words (102–150 whitespace-delimited words including Markdown, versus 73–96 for D). We kept all within the predeclared character limit. These comparisons cannot isolate planner ability from plan length, style or algorithm advice.

### More thinking and review

[Budget control](SECOND.md) F used the same 1,024-token reasoning ceiling in one call as C across two calls. C won six tasks and lost three head-to-head. These ceilings do not equate actual compute. F for the first 12 was added after seeing their grades. On the harder eight, asking the model to identify state, update order and an edge case inside that same call (G) solved **5/8** in 290 seconds, versus F's **4/8** in 272 seconds. G recovered ledgerbook and lost none, short of the two-gain threshold.

[Independent review](REVIEW.md) H received the original request and the C answer, with no grade, tests or plan. It fixed crate and stitch, broke raffle and left 11 answers byte-identical. Its extra 692 seconds bought one net solve, missing the retention criterion. C calls are reused in H and charged to its time. Never add the rows together.

### What happened when tests supplied evidence?

A [supervised development replay](FEEDBACK.md) reached **15/20**, including all twelve original C solves. A fresh agent saw only the task prompts and supplied 120 candidate inputs. We removed three exact matches to the frozen cases and used local oracles for the expected integers. The 117 new examples from the [input list](examples.json) exposed all eight C failures. Qwen4 received only the first one or two failed examples per affected task, its code and the original problem. One 1,024-thinking retry recovered crate, roster and kiln, preserving every earlier success. Five tasks still failed. The same 15 passed both the original and expanded checks.

The [conditional workflow](../../results/2026-12-14/lab-45/outcomes.json) took 1,001 seconds of Qwen4 time plus 1.33 seconds of grading, or 53.9 solves per measured hour. It beat reviewing every answer on these tasks. The example author and trusted expected results add information and preparation costs outside those figures. This was a replay on known tasks, with 48 model calls including the original 40. Test it next on independent projects with existing regression checks.

## Try the two-pass workflow

With an idle, qualified 32K model on loopback port 8094 via the [SSH tunnel](../../SETUP.md), run from the repository root. Use a self-contained Python request with one function signature and all relevant rules. Resolve missing decisions first.

```sh
python3 -B -m quality.decomp45.solve <<'TASK'
def first_gap(values):
Return the smallest missing positive integer. Ignore duplicates and negatives.
The caller passes a list of integers and expects 1 on empty input.
TASK
```

The [lab command](solve.py) prints the visible plan to standard error and the untested answer to standard output. Review both. It uses the [restricted function instructions](../public32/prepare.py), with no imports, writes, tools, history, automatic execution or retries. The original problem stays in the solver request. Planning notes are untrusted reference data. This is a standalone coding trial. Chat, Cline and installed settings are unchanged.

For a correction, supply one or two **reviewed failures** from your own testing as JSON. Each example contains the positional argument list and expected integer. This command only sends a single correction request. Review and test the replacement independently.

```sh
python3 -B -m quality.decomp45.solve --correct <<'TASK'
{
  "task": "def first_gap(values): Return the smallest missing positive integer.",
  "implementation": "def first_gap(values): return max(values) + 1",
  "examples": [[[[1, 3]], 2], [[[]], 1]]
}
TASK
```

## Reproduce the comparison

Read the [frozen plan](PLAN.md) first. We used Qwen4-35B-A3B IQ1_M on a Jetson Orin NX 16 GB with the existing Q8 DFlash2 depth-four boost profile. The [client](client.py) used temperature zero, seed 1, 32K boost, ordinary drafting and cold requests except B's cache-enabled answer. Every A–D solver had 512 reasoning tokens within 3,072 total. B's actual planner used 256 within 768. C planned separately with 512 within 1,024. An invalid check blocks B. All visible responses were reviewed as text before [restricted Mac grading](../README.md). The worker requires exact type and value without input mutation, under CPU and wall limits. A, B and F hit the worker resource limit on roster. All 168 live calls for A–H used the coding route and signalled thinking. No cutoffs or format failures. The one-second client guard peaked at 48.468 °C with 1,938 MiB minimum available memory.

```sh
out=results/2026-12-14/lab-45
for manifest in "$out"/*.sha256; do shasum -a 256 -c "$manifest" || exit 1; done
python3 -B -m unittest discover -s quality/decomp45
python3 -B -m quality.decomp45.compare | diff - "$out/summary.json"
python3 -B -m quality.decomp45.outcomes | diff - "$out/outcomes.json"
```

For fresh work, [prepare](prepare.py) writes separate blind inputs for D and E under a new private working directory. Supply string maps keyed by task ID as plans.private and solutions.private. Run preparation again to stage the client. [Second bank preparation](extra.py) uses the fresh subdirectory. Only transfer the client bundles to new private run directories under the Jetson runtime. Follow the [live checks](../../AGENTS.md#run-jetson-experiments-safely), launching each [guarded run](run) detached via Bash from the runtime root. Retrieve exit, guard.csv, rows.jsonl and answers.private for local review. [Collect](collect.py) accepts the private root, run name and fresh output directory. The [review](review.py) replay requires both earlier runs. Only hashes, aggregate grades, test definitions and telemetry belong in Git. The [feedback replay](feedback.py) requires manually reviewed C answers before screening, and another review of the new candidates before scoring. Keep these tasks out of future independent comparisons.
