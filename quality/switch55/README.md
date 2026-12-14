# Round 55 · Leaving and returning to a coding task

[Predeclared comparison](PLAN.md) · [Offline selector](../../chat/history55.py) · [Cline evidence](../cline55/README.md) · [Guarded procedure](../../jetson/switch55/README.md)

**Decision.** Keep the full transcript in the API and Cline. The selector is an offline experiment. It drops some earlier user requirements and cannot safely split the combined tool result and new prompt we observed after a Cline restart. Ordinary traffic does not create or restore slot files.

## What happened on the Jetson?

[All three matched trios](../../results/2026-12-15/lab-55/full.json) used a one-checkpoint limit in the isolated server. Each method got 17/18 individual answers correct. All six returns per method recovered the exact facts. Each method missed the same doubling question in the last trio. No unconstrained answer cut off, no restore fell back, and no candidate passed the [adoption criteria](PLAN.md).

| Request history | Direct follow-up | Through main return | Through side return | Entire sequence | Correct |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full, kept in cache | 0.514 s | 4.47 s | **5.28 s** | **79.99 s** | 17/18 |
| Selected, replay on switch | 0.527 s | 78.03 s | 81.52 s | 156.20 s | 17/18 |
| Selected, save and restore | 0.523 s | 5.62 s | 6.50 s | 81.19 s | 17/18 |

Columns give separate medians. Both return columns start when the user asks the side question. The entire sequence starts before the 25K input. The main return with full history reused 25,846 tokens and processed 36 fresh. Replaying the selected main history processed 25,064 fresh tokens. Even though the side question by itself took only 2.63 seconds with selection versus 3.09 with full history, rebuilding the main task cost about 75 seconds.

| Median first visible text after the switch started | Main return | Side return |
| --- | ---: | ---: |
| Full | 4.19 s | 5.08 s |
| Selected | 77.75 s | 81.34 s |
| Snapshot | 5.34 s | 6.32 s |

**Why snapshots still matter.** Across both saved prefixes the trial wrote 993,303,680 bytes per sequence. The two saves together took a median 1.11 s and the two restores 0.41 s. The OS page cache stayed warm. There was no forced flush or eviction. Restores reused exactly 25,028 and 828 tokens. As in [Round 52](../snapshot52/README.md), snapshots beat cold replay. When both tasks fit in the same warm conversation, saving anything to disk cost extra. Revisit snapshots for a genuinely displaced prefix or a task too large to fit alongside a second one.

## Does the request keep the necessary evidence?

The selector takes a temporary copy of messages for each request. A complete arithmetic question or a labelled side question can start a detour. Explicit returns refer to either exchange. The client keeps its original transcript. In the fixture, the selector retains system and developer messages, caller-pinned turns and some shared instructions. It falls back to the incoming request on unknown tool structure, pending decisions, inconsistent project or task IDs, stale source and ambiguous references. A fallback cannot recover content missing from the incoming request.

- [Development tests](../../chat/test_history55.py) cover seven earlier rules, identical final prompts, both returns, source reuse, ambiguous functions and a simulated Git action. The last test compares the destination, branch and ordered commit IDs in memory. Nothing runs. A different branch, extra commit or changed destination invalidates the match.
- [Eight additional pairs](confirmation.py) used the same final question with and without an earlier constraint. The cases were fixed separately before scoring. The selector shortened 7/8 controls but retained the necessary turn in only **2/8** cases with a constraint. It missed octal formatting, modular arithmetic, an answer prefix, a tax assumption, a fallback region and the meaning of a unit. These [results](../../results/2026-12-15/lab-55/constraints.json) measure evidence availability before inference.
- In a [diagnostic after scoring](test_editor_views.py), explicitly pinning the whole earlier turn kept all eight constraints through both Check task and answer construction. Those tiny conversations then offered no input savings. The test used a scripted response and known pins. Finding the right pins automatically remains open.
- [Cline CLI 2.14.0](../cline55/README.md) kept all six marked answers locally. None of the five resumed API requests included the preceding answer markers. Each new question arrived inside a message that also carried a file result. All eight provider requests stayed intact. A changed file left the earlier value in the transcript. Verify the current source before resuming work.

## Jetson method

A fresh synthetic project supplied two Python modules and a build decision. After a direct follow-up the user switched to an unrelated packing question, followed up on it, returned to the source constants and returned again to the packing list. The [API client](client.py) measured three matched trios with rotating order. Each arm started with 25,000 fresh tokens. Side prompts measured 800 tokens on their own. All arms used the same pinned 32K boost engine, coding route, greedy sampling, seed 1 and thinking off. No source was executed.

The first four answers each used a one-digit grammar and an intentional one-token limit. The two returns each had 48 tokens to produce an exact JSON array. This tests retrieval across a switch. It does not measure general coding accuracy, editing, planner quality or command execution. The side exchange and both returns are timed together, including view selection, prompt rendering, token counts, snapshot operations and validation. Whole-sequence time also includes initial processing and the uninterrupted follow-up. The harness checks the template and token count even when a production client might omit that step.

The [first short run](../../results/2026-12-15/lab-55/initial-stop.json) at the normal checkpoint setting stopped at **933 MiB** available. The guard restored service. For a separate comparison we limited only the isolated server to **one context checkpoint per slot**. The [amended smoke run](../../results/2026-12-15/lab-55/smoke.json) passed all 18 answers with at least 2,155 MiB free and a peak of 45.718 °C. This change applies to every comparison arm. No checkpoint tuning was deployed. The full comparison peaked at 49.187 °C with at least 2,025 MiB available. The manager removed the temporary slots and restored healthy 32K boost chat after each trial.

## Reproduce

Run from the checkout root.

```sh
python3 -B -m unittest discover -s chat -p test_history55.py
python3 -B -m unittest discover -s quality/switch55
python3 -B -m quality.switch55.confirmation
python3 -B -m unittest discover -s jetson/switch55
```

Use the [Cline fixture](../cline55/README.md#run-locally) separately. For live work use the [isolated launcher](../../jetson/switch55/README.md) and an idle qualified Jetson only. Treat these cases as used. Reserve fresh cases for a future design.
