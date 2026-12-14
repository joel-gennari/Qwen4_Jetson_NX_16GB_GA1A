# Round 50 · Replaying five Opus 5 challenges with Full thinking

14 December 2026 · [Protocol](PLAN.md) · [Original observations](../quiz48/README.md) · [Prior GA1A run](../design48/README.md) · [Measured results](../../results/2026-12-14/lab-50/replay.json)

## What we compared

The five prompts came from a search that stopped at the first verified Opus 5 Medium mistake. We kept the original answers from fresh Claude Project threads, including the miss. We excluded the different Opus 5.5 worker as before. No new questions were sent to Claude. Budgets, interfaces and runtimes differ. This is a replay of known cases.

The earlier GA1A control used Short (512 thinking tokens in 3,072 total) with no planner. We verified the exact question hashes. This time the Jetson ran the production browser helper at `20c219c` with Check task, Full (1,536 thinking in 16,384 total) and a fresh Short Check answer (512 in 2,560). The model received each original question in its own chat. The optional run prefixed `/auto-design` and included two classification calls. No tools, examples, grading hints or user feedback. The model saw no answers from other runs. Each review saw its own first reply.

## Results

**No additional exact solves.** Opus 5 Medium passed four of five. GA1A Short had passed none. Full thinking also passed none on either path, and no review recovered a pass. The optional path produced one mathematically equivalent value that missed the reduction instruction.

| Challenge | Reference | Opus 5 Medium | GA1A Full, local | GA1A Full, /auto-design |
| --- | --- | --- | --- | --- |
| Combinatorial counting | 312 lamp sets | Pass | Wrong count | Wrong count |
| Minimum-cost journey | 236 total fare | Pass | Wrong fare | Wrong fare |
| Conditional probability | 2/3 | Pass | Wrong value | 6/9, unreduced |
| Character extraction | `omteomtesosmttam` | Pass | 16 letters, wrong sequence | 14 letters |
| Repeated-letter lengths | 68, 125, 45, 39, 91, 92, 60 | Three lengths wrong | Eight runs | Eight runs |

Both routing methods left all five tasks general. All ten first answers completed with a thinking signal. The local review removed formatting from two wrong numbers and changed the probability to another wrong value. The optional review removed formatting from one wrong number and hit its 2,560-token cap on character extraction. The remaining five reviews repeated their original answers. We counted the cutoff as a failed review.

| Workflow | First /5 | Review /5 | Calls including planning and reviews | First-answer tokens including thinking | Total seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Local | 0 | 0 | 15 | 7,744 | 392.74 |
| /auto-design | 0 | 0 | 25 | 7,735 | 392.80 |

One guarded batch, 40 calls. Peak 49.625 °C, minimum 2,094 MiB available. Exit zero, original boost profile and process, library checks passed and slot idle afterwards. Times include planner, any selection and review. They describe one run only.

## Interpretation

After seeing the probability reply, we added an exact rational comparison as a diagnostic. Of the eligible prize and coin outcomes, six of nine include D. The required reduced fraction is 2/3. The optional route returned 6/9 and its review repeated it. Both fail the original instruction. We cannot tell from the reply how Qwen4 obtained that value.

Both paths used the same weights. A general route still sees the typed command on the optional path. Changing the prompt and the review settings can change an answer even when the same route is selected. These questions do not measure the quality of design critique, interface wording or frontend implementation. Keep these examples for regression checks. For a future accuracy trial use unseen questions with independently verified answers and report any tool-assisted workflow separately.

## Verify

Run from the source root. The first suite reconstructs the original questions with two reference methods. The second checks the eligible questions, order, prompt hashes and grading. Private output stays outside Git.

```sh
python3 -B -m unittest discover -s quality/quiz48
python3 -B -m unittest discover -s quality/replay50
```

For a diagnostic replay, use a fresh private directory outside the checkout. Preparation stages the helper, client and question text without answer keys. Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) and [guarded run instructions](../decomp45/README.md#reproduce-the-comparison). Check dispatch, exit status, guard and original service. Retrieve exit, guard.csv, rows.jsonl and answers.private to the prepared folder before reporting. Inspect responses as text only.

```sh
work=$(mktemp -d)
python3 -B -m quality.replay50.replay prepare "$work/batch"
# After the guarded run and retrieval
python3 -B -m quality.replay50.replay report "$work/batch"
```
