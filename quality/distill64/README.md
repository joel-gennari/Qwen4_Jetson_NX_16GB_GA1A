# Round 64 · Distilling conversational requests

[Design](PLAN.md) · [Primary scores](../../results/2026-12-15/lab-64/summary.json) · [Delivery control](REMINDER.md) · [Longer conversations](STRESS.md)

**Keep the conversation available.** On the short tasks, one direct request with explicit formatting guidance had the highest exact score. On the longer tasks, a separate interpreter gained one answer. Reserve longer conversations with corrections and conflicting examples for a fresh comparison of all three workflows. Keep ordinary chat, API and Cline behaviour unchanged.

## Short conversations

| What reached the solver | Development /10 | Confirmation /10 | Total /20 | With the same format reminder /20 |
| --- | ---: | ---: | ---: | ---: |
| Original conversation | 5 | 5 | 10 | **20** |
| Distilled instruction | 8 | 4 | 12 | 18 |
| Conversation plus instruction | 9 | 7 | 16 | 19 |
| Independently written concise instruction | 3 | 3 | 6 | Untested |

**The first apparent gain came mostly from delivery.** Compared with direct, using both texts gained seven cases and lost one. Six of the seven gains already contained the correct value in the direct answer with unwanted formatting or commentary. On kiln the original answer selected an unpaid ticket. Both two-pass methods preserved the earlier paid requirement. On byline the generated instruction correctly required surnames but both solvers returned full names. [Manual inspection](../../results/2026-12-15/lab-64/review.json) found the requested value in 19/20 direct and 19/20 combined answers, with different mistakes. This diagnostic is separate from the strict scores. It does not rescue any failed reply.

**A shorter handoff can change meaning.** The interpreter retained 63 of 64 literal probes. These probes miss important errors. On mural it described the border as outside the rectangle, losing the inside boundary. On seabirds it changed dropping later repeats to removing repeated codes entirely. It also repeated the fixed table on seabirds and the original caption on caption. Several instructions recounted abandoned options. No handoff was blocked. None of the primary calls hit its output limit. The combined prompt recovered the correct mural and seabirds answers, but the model had to read both texts in full. There was no conditional lookup.

**The delivery comparison** used the [existing reminder](../../chat/specialists.py) as a system message. We replayed each handoff exactly and kept the original scores. The [direct and distilled comparison](REMINDER.md) was frozen during development. The [combined check](BOTH.md) followed inspection of both primary splits. These are matched follow-ups on the same tasks. The 20/20 direct result warrants a harder test. It does not establish a universal improvement for open-ended chat.

**Request cost.** Median interpretation time was 10.55 seconds. Distillation reduced primary solver input from 3,787 to 2,551 tokens across 20 cases, a 32.6% saving. Including the interpreter took 9,438 input tokens. Both texts used 5,584 solver tokens and 12,471 total input tokens. Direct, distilled and combined requests took 138.7, 280.8 and 319.0 seconds summed. The initial efficiency criterion failed. The subsequent quality comparison prioritises verified answers regardless of time.

## What the solver saw

The [primary bank](bank.py) has 20 synthetic conversations. Each has two or three user messages separated by a neutral acknowledgement. An independent author wrote a concise version before testing. Local [reference tests](test_bank.py) reconstruct each expected answer. The conversations range from 83 to 134 words. The [six longer cases](stress.py) have three to five turns and 196–256 words. They include changes of mind, examples, distractors, corrections and constraints that remain binding.

All trials used the same loaded IQ1_M boost on the Jetson, one idle 32K slot, greedy decoding, seed 1 and cold requests. The ordinary automatic inference router stayed enabled. [Direct](workflow.py) saw all the turns, with up to 1,536 thinking tokens. The interpreter saw those turns plus its instruction and could think for 1,024 tokens. The solver could think for 512. Every call allowed another 512 output tokens. We detected the thinking signal and discarded the reasoning stream.

The fresh solver saw the visible instruction alone, stripped of surrounding whitespace, with any fixed evidence appended verbatim. It received no prior turns or plan. The comparison with both versions kept the original turns and treated the same generated instruction as advisory. The concise control received only the author's short request and the same evidence, with the direct budget. The model never saw the grading key in a request. The two coding tasks per primary split required exact text or data. No project edits, generated code execution, automatic tools, retries or live user data were involved.

We measured a successful first response by exact case-sensitive text after trimming outer whitespace and a normal stop. Markdown wrappers and extra commentary fail. The format counter recognises only the narrow set of wrappers in the [grader](report.py). Other misses can include explanatory prose. Review the visible answers separately before attributing a difference to task comprehension. The token counts are full rendered solver inputs. The time is summed request wall time including prompt processing and generation. Each workflow pays for its interpretation even when shared. Authoring, setup, grading, transfers and manual review are excluded. These are small quality screens. They give no sustained speed estimate or evidence about warm chat sessions.

## Longer requests and additional thinking

The [longer screen](../../results/2026-12-15/lab-64/stress-summary.json) used the same reminder in all three solver workflows. Direct solved 5/6, the original interpreter followed by a fresh solver solved 6/6, and a tighter interpretation prompt solved 5/6. Both handoffs recovered packets, which combined filtering, an obsolete example, a changed deduplication rule and a new display limit. The direct answer included the column label. The shorter handoff preserved the uppercase rule on compass but its solver used title case. The stricter prompt also repeated the notice on press. It reduced median instruction length from 103 to 46.5 words and total solver input from 1,348 to 923 tokens. It lost a strict solve, missing the criterion for preferring the shorter wording. One extra solve on six questions needs independent confirmation.

The [higher thinking ceiling](../../results/2026-12-15/lab-64/full-summary.json) left all 40 short two-pass replies byte-identical. The [budget comparison](FULL.md) also covers the longer cases as a separate diagnostic after inspecting initial answers. Some of the longer solver calls generated more than 512 total tokens, including visible text. At 1,536 solver thinking tokens, [all 12 longer answers](../../results/2026-12-15/lab-64/long-budget-summary.json) also retained their exact hashes. Total generation grew on harvest with the first interpreter and on packets with the compact interpreter. The visible answers stayed the same. The short tasks and the longer cases remain separate.

All 247 requests across 11 guarded jobs finished normally. The highest temperature was 48.5 °C and the lowest available RAM was 1,740 MiB. This includes five smoke calls. Each job verified boost and the loaded libraries before and after. The same idle server remained healthy. The comparison used the 16 GB Orin NX, with no other host or precision tested.

## Reproduce the measurements locally

From the repository root, check the frozen inputs and recompute the summaries from the sanitised measurements.

```sh
d=results/2026-12-15/lab-64
shasum -a 256 -c "$d/frozen.sha256" "$d/reminder.sha256" "$d/stress.sha256" "$d/both.sha256" "$d/full.sha256" "$d/long-budget.sha256"
python3 -B -m unittest discover -s quality/distill64
python3 -B -m quality.distill64.report | diff - "$d/summary.json"
python3 -B -m quality.distill64.both | diff - "$d/both-summary.json"
python3 -B -m quality.distill64.full | diff - "$d/full-summary.json"
python3 -B -m quality.distill64.screen | diff - "$d/stress-summary.json"
python3 -B -m quality.distill64.long_budget | diff - "$d/long-budget-summary.json"
```

For a development replay, follow the [Jetson procedure](../../AGENTS.md#run-jetson-experiments-safely). Stage a new private client bundle with `python3 -B -m quality.distill64.prepare NEW_DIRECTORY smoke`. Copy its contents to a fresh private directory under the Jetson runtime. From the runtime root, with the qualified server idle, use `nohup bash DIRECTORY/run >DIRECTORY/dispatch.log 2>&1 </dev/null &`. Only run one bundle at a time. Verify the guard, exit, loaded libraries, profile and idle service before retrieving private results and proceeding to dev or confirm. Keep every source bundle and response outside Git.

Use [report.collect](report.py) on the returned directory after reviewing the synthetic text. Preserve the existing results. Use a separate output path for any replay. The [reminder builder](reminder.py) checks the original evidence before using private handoffs. The [stress runner](screen.py) stages a separate five-call comparison. All scored examples and the smoke are used. Reserve fresh conversations for any independent comparison.
