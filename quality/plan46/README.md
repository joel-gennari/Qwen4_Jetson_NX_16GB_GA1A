# Round 46 · Does a separate planning pass help Qwen4?

**Qwen4 solved 6 of 12 tasks directly, 8 with its own plan and 11 after correcting the planned answers that failed independent examples. Opus 5 Medium solved 12 on its first project replies.** The one remaining difference was a path counter. Qwen4 had feedback for the 11, so the closest first-pass comparison is 9 versus 12. This small sample cannot establish general parity.

| Workflow | First answer | With example feedback | What changed |
| --- | ---: | ---: | --- |
| A · Direct, 512 | 6/12 | 6/12 | Two retries improved individual checks |
| C · Plan then implement | 8/12 | **11/12** | Three of four retries solved the task |
| F · Direct, 1,024 | **9/12** | 9/12 | Two retries in a [later control](FOLLOWUP.md) |
| K · Direct, 2,048 | 9/12 | — | Same nine solves as F |
| G · State reminder | 7/12 | — | Fixed rotor but lost three F solves |
| J · Algorithm design then code | 8/12 | — | Swapped studio for shelf relative to C |
| Opus 5 Medium · Claude Project | **12/12** | — | Passed all 1,008 checks |

## What improved accuracy

1. **Planning helped against the short baseline.** It fixed gallery, crossing and studio, but broke shelf. Explicit tasks improved from 3/6 to 5/6. Caller-dependent tasks stayed at 3/6. This passed the net-gain screen. A single longer answer solved the same three additions and kept shelf. Splitting calls failed the stronger comparison. The longer 2,048-token allowance and algorithm design prompt each failed their own improvement criteria.
2. **A concrete counterexample let Qwen4 repair an omission.** In shelf, a read of an already loaded item must refresh its position in the eviction order. The plan focused on misses and the implementation ignored hits. A failed example led the correction to update recency while preserving the pin. The corrected code passed all 84 hidden cases. On rotor the correction retained the cheapest route in each direction. On gradient it aligned the no-result value with the tests.
3. **Feedback quality matters.** Five examples found all four C failures, two of six A failures and two of three F failures. Across the 12 tasks, the same examples therefore prompted different numbers of retries. C2 recovered shelf, gradient and rotor without losing an earlier solve. Quarry still merged paths with zero and one inspection. The correction passed only 32 of 84 checks, down from 39. We kept the correction as planned. The [exploratory F2 control](../../results/2026-12-14/lab-46/followup.json) failed to catch up. Both the coverage and content of feedback varied with the initial solution, so this cannot isolate a causal interaction.

**One apparent error was an ambiguous specification.** In gradient the caller resets its highlight on a false value. The grader wanted integer zero and C returned `None` on exactly the nine no-result cases. Locker has a similar convention. [Allowing either](../../results/2026-12-14/lab-46/followup.json) changes C from 8 to 9, A2 from 6 to 7 and F2 from 9 to 10. Dropping both tasks gives A 5/10, C 7/10, F 8/10, C2 9/10 and Opus 10/10. Preserve the original scores. Specify the absence convention explicitly in future algorithm tests or accept all outcomes valid for the caller.

**One reviewed function was unsafe to run.** The J rotor answer doubles its route list at each direction choice. A hidden case has 26 moves to a different position, requiring 67,108,864 entries. The grader limits CPU and time without a memory ceiling. We added a [hash-based refusal](collect.py) after review and before hidden grading, retained the [initial collector digest](../../results/2026-12-14/lab-46/preflight.txt) and counted this as one unsolved resource restriction. The 84 associated checks were withheld. All other first answers were graded. No format failures or token cutoffs occurred. The G gallery answer stopped normally but returned an unfinished placeholder.

## Is the earlier 20-point gain repeatable?

| Synthetic bank | Direct 512 | Plan then code | Direct 1,024 |
| --- | ---: | ---: | ---: |
| [Round 45 first](../decomp45/README.md) | 5/12 | 9/12 | 5/12 |
| [Round 45 harder](../decomp45/SECOND.md) | 3/8 | 3/8 | 4/8 |
| [Round 46](../../results/2026-12-14/lab-46/summary.json) | 6/12 | 8/12 | 9/12 |
| Combined | 14/32 | **20/32** | 18/32 |

Self-planning improved on the short answer by 20 percentage points in [Round 45](../../results/2026-12-14/lab-45/summary.json) and 16.7 in this bank. Pooled gain **18.75 points** with eight wins and two losses. Exact paired two-sided p = 0.109 pooled and 0.625 on the new bank. Against a single 1,024-token answer the pooled difference shrinks to two tasks. Only Round 46 included Opus. Keep self-planning and supervised correction optional. Compare both approaches with the same trusted tests on fresh projects before changing defaults.

The two-stage idea is established. [Jiang et al.](https://arxiv.org/abs/2303.06689) studied self-planning in 2023. A [later planner and coder study](https://arxiv.org/abs/2611.04320) investigated combinations of different model sizes. [Claude Code](https://code.claude.com/docs/en/common-workflows) offers a planning mode. The local question is which workflow reliably helps this particular quantized deployment.

## How to interpret the experiment

We froze [12 new requests](tasks.py), [1,008 hidden checks and 60 feedback examples](cases.py), the [main comparison](PLAN.md) and [two additional controls](EXTRA.md) before grading. A separate author prepared these tasks. Each supplied a Python function signature and caller excerpt. Six spelled out the rules, six relied on caller conventions. The model had all the information needed. No user decision, repository exploration, patch application or multi-file edit was required. These tasks are now used.

The unit of success is a whole function passing **all 84 hidden checks**, including edge cases, exact return types and unchanged inputs. The 84 checks for one task are correlated. Treat the paired sign test as descriptive on a small, intentionally selected bank. Ties say little about equivalence, especially when there are few disagreements. Prompting changes the performance of the workflow. The model weights never changed.

### What the prompts change

- **A, F and K** use the unmodified request with 512, 1,024 or 2,048 thinking tokens respectively.
- **C** asks Qwen4 for a short ordered plan that includes the rules and a distinguishing edge case. A separate call sees the full original task with the plan as untrusted notes. This differs from [Check task](../../chat/CHECK_TASK.md), which asks a human for a missing decision. Both calls get 512 thinking tokens.
- **G** uses the [state and edge reminder](../decomp45/extra.py) inside one 1,024-token call. **J** uses the same two calls as C and changes the planning request to specify [state, initial values, transitions and return logic](extra.py). The thinking limits match F, though a separate visible plan adds generation and context.
- **A2 and C2** give each original answer five independent examples in the restricted grader. Only failures trigger one 1,024-token correction with the original task, previous answer and at most two failed examples. The revised answer always counts. Passing the screen leaves the answer untouched. All retry decisions were made before consulting hidden results. These workflows require trusted examples with known outcomes.

### Claude Project comparison

A new thread per task in one user-selected Claude Project. The coordinator was set to Opus 5 and the completed worker panes showed Opus 5 Medium. We supplied A's exact task text after a routing instruction to start a named thread, pass the task verbatim, avoid tools, execution and other context and return the answer unchanged. The coordinator and project memory can introduce context. We cannot verify the internal handoff or equalize sampling and reasoning. The first thread briefly showed a disabled Opus 5.5 High selector while loading, then Opus 5 Medium. Model names are UI observations. No private checkout, hidden tests, Qwen answers or feedback examples were supplied.

We took the final worker message in each thread, excluding separate progress updates and coordinator echoes. Each final contained one Python block, copied with indentation and saved with a normalized fence. Hashes identify those local copies. The grader accepts a plain function or one Python fence. We separately check for a sole block inside extra prose after a format failure. Grades are for these project answers, with no hardware or cost comparison.

### Reproduce and inspect

From the repository root, replay the recorded measurements without model access or generated code.

```sh
d=results/2026-12-14/lab-46
shasum -a 256 -c "$d/frozen.sha256" "$d/extra.sha256"
python3 -B -m unittest discover -s quality/plan46
python3 -B -m quality.plan46.report "$d/run.json" | diff - "$d/summary.json"
```

For a development rerun, create a new private work directory outside Git. Stage two separate runs with the commands below. Set up any external comparison only with permission. Place the reviewed final responses in the private root named after each task ID with the suffix `.private`.

```sh
umask 077
work=$(mktemp -d)
python3 -B -m quality.plan46.prepare "$work/first"
python3 -B -m quality.plan46.extension "$work/extra"
```

Follow the [device rules](../../AGENTS.md#run-jetson-experiments-safely). Run each new bundle separately on idle boost using the [guarded launcher](../decomp45/run), with the bundle contents under a fresh private runtime directory. Verify the input digest, library maps, PID, profile, exit status, idle health and guard readings. Collect only `exit`, `guard.csv`, `rows.jsonl` and `answers.private` back into the matching bundle. Read every candidate as text before restricted synthetic grading. No hidden reasoning is saved.

```sh
python3 -B -m quality.plan46.collect --reviewed "$work" screen
# Run the generated retry bundle if present and inspect all replies first.
python3 -B -m quality.plan46.collect --reviewed "$work" score > "$work/run.json"
python3 -B -m quality.plan46.report "$work/run.json"
```

All Jetson requests use the same 32K boost profile, standard drafting and batching, zero temperature, seed 1, no prompt reuse, 1,024 total tokens for planning and 3,072 for answers. The first four arms rotate positions over each block of four tasks. J and K alternate within each group in a separate run. The [summary](../../results/2026-12-14/lab-46/summary.json) records board request time, actual token counts and Mac grading separately. For a corrected workflow, include its initial calls, screen, any correction and final hidden verification. Rows share calls. Exclude human review, transfer, setup and server wake time. Use accuracy as the decision criterion here.

The [development control](followup.py) reuses the same private inputs. Run the first command after reviewing the first answers. Run and inspect the resulting `longretry` bundle using the same procedure before the second command.

```sh
python3 -B -m quality.plan46.followup --reviewed "$work"
python3 -B -m quality.plan46.followup --reviewed "$work" --primary "$work/run.json"
```
