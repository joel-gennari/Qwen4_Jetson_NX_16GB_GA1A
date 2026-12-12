# Round 27 · Can the same model catch its own mistakes?

[Development plan](PLAN.md) · [Independent plan](CONFIRM.md) · [Per-arm totals](../../results/2026-12-13/lab-27/summary.json)

**On 12 new repairs, a fresh Short review improved 5/12 to 9/12.** It preserved every initial solve and cost about 49 seconds per extra fix. An Off review reached 6/12 by finishing a truncated answer. In development the Short reviewer also broke a correct solution. Keep review optional and check any suggestion against independent tests.

## What the reviewer saw

Each [request](prepare.py) contained only the original problem, the visible proposed answer and the same review instructions. The problem included the original examples on the deliberately broken code. We supplied no new outcomes, hidden cases, prior messages or private reasoning. The same Qwen4 model used a fresh context with no tools. It was asked to check an edge case, repeat a correct answer exactly or return the corrected answer in the requested format. The reviewer could still be influenced by the proposed answer.

We compared the final suggestion against the first answer with **no selection by grade**. The [chat helper](../../chat/answer_check.py) displays a suggestion separately and labels a truncated original. Chat permits 2,048 output tokens for an Off review and 2,560 total with Short. The one-line benchmark allows 128 with Thinking off and 1,536 total with Short. Both Short limits include up to 512 reasoning tokens. The benchmark compares response hashes exactly. Chat ignores leading and trailing whitespace when detecting agreement.

## Results

| Bank | First + review | Solved | Wrong | Format | Cutoff | Tokens/s | Request + grading | Solves/hour |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Earlier | Off | 17/30 | 12 | 1 | 0 | 42.22 | 67.20 s | 911 |
| Earlier | Off + Off | 18/30 | 10 | 2 | 0 | 36.97 | 148.71 s | 436 |
| Earlier | Off + Short | 21/30 | 8 | 1 | 0 | 35.16 | 481.21 s | 157 |
| New | Off | 5/12 | 5 | 1 | 1 | 44.67 | 29.27 s | 615 |
| New | Off + Off | 6/12 | 5 | 1 | 0 | 39.97 | 62.93 s | 343 |
| New | Off + Short | 9/12 | 3 | 0 | 0 | 34.23 | 226.67 s | 143 |

Each row scores the final output only. The first attempt and review both count toward timing and generation rates. The samples are small and all tasks involve one-line Python repairs. More reasoning might explain the improvement. Only the six overlapping tasks below compare against a single Short attempt.

## Earlier repairs

All 30 ordinary Off answers from [Round 25](../direct25/README.md) were eligible. The Off reviewer changed five answers. One of four rewrites of failing answers fixed **unique_frames**, which had incorrectly required a repeated pair to include the first item in a window. Both displayed checks had missed the bug. The review of **toll** introduced a syntax error. Two more rewrites stayed wrong. For **top_band**, both shown examples now passed, but the total fell from 46/82 to 43/82. The rewritten threshold assumed there were at least k distinct values. The one rewritten success, **drift**, still passed.

The Short reviewer changed 12/30 answers and kept three errors byte for byte, including **unique_frames**. It fixed **badges**, **top_band**, **recall**, **balance** and **tie_break**. The original **recall** and **balance** had passed both examples. One correct answer regressed. **diverge** summed differences for pairs at least k positions apart when the task required exactly k positions. With five fixes and one loss, the net gain cost about 104 seconds of additional measured time per extra solve. The six preselected tasks were also used to decide whether to extend the trial.

## Is extra thinking enough?

These six tasks were selected before [Round 25](../direct25/PLAN.md). They overlap the 30, so the six scores cannot be added to the larger sample.

| First answer | Review | Solved | Wrong | Format | Request + grading | Solves/hour |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Off | None | 4/6 | 1 | 1 | 13.64 s | 1,056 |
| Off | Off | 4/6 | 1 | 1 | 30.10 s | 478 |
| Short | None | 5/6 | 1 | 0 | 87.20 s | 206 |
| Short | Off | 5/6 | 1 | 0 | 103.60 s | 174 |
| Off | Short | 5/6 | 0 | 1 | 101.09 s | 178 |

A single Short attempt and Off followed by Short each solved five. They failed different tasks. **tie_break** omitted the empty case in the first Short answer. A Short review of the Off answer got that right but used prohibited methods on **slow_lane**. Off review repeated all six Short answers exactly, including the error. No cutoff in these comparisons. The Short review gained a solve without regression relative to Off alone, triggering the planned extension to the other 24.

## New repairs

All 12 [new tasks](replicate.py) used the same two-file layout with a broken metric and an unchanged caller. A [separate implementation](test_replicate.py) agreed on all 984 frozen outcomes before generation. Off review changed only **anchors**. The initial answer ran out of tokens after starting a correction in its visible reply. The reviewer returned a complete expression that passed. On the 11 complete proposals the result stayed 5/11. **split_cost** passed both shown cases despite omitting the absolute value.

Short rewrote five proposals. It fixed three logic bugs and one format failure, with no lost solves. **busy_days** had wrongly excluded negative entries, **bouquets** had counted repeated values and **jump_back** had measured from the start of the sequence. **invoices** used a forbidden assignment expression. All four original answers had stopped normally. The review of **anchors** passed both displayed examples but confused distance with frequency. **renewals** and **split_cost** stayed wrong byte for byte.

Use new projects for any follow-up, with a single Short attempt on every problem and the same reasoning budget for review. The [12 new tasks](replicate.py) and all replays are used.

## Measurement and limits

- Each repair needs a normal stop, a single valid return statement, all 42 direct checks including two displayed examples and all 40 caller checks. We inspected the synthetic responses as text before [restricted Mac grading](../direct25/grade.py). The worker checks exact result type and argument mutation. No chat reply or timing-suite output enters that grader.
- The first answers in development came from the earlier 32K resident process using ordinary automatic drafting. Every new request used the normal live 32K boost process with automatic drafting. The settings were greedy seed 1, presence penalty 1.5, physical batch 1,024 and zero cache hits. Each checked the edit route and the expected presence or absence of a reasoning signal. The client retained only visible text privately.
- Costs include every request and grade, including the initial attempt, failures and repeated answers. They exclude loading, transfer, manual inspection and browser work. Generation rates divide total generated tokens, including reasoning, by summed generation seconds. The saved median measures time to first visible text in the final request. The comparisons describe these samples and include historical timings. No paired speed trial was conducted.
- The first preflight stopped on a connection check before any inference. We confirmed an idle slot and no connections, added a one-second delay after the health probe and repeated with a fresh directory. The source of the connection is uncertain. The monitor guarded the client only. Across 102 new requests the guard sampled at most 50.25 °C and at least 2,099 MiB available. Every completed dispatch exited zero, checked the loaded libraries and preserved the original healthy boost process.

## Replay without a model

From the repository root, use the saved checks, hashes and measurements. No private text is needed.

```sh
out=results/2026-12-13/lab-27
shasum -a 256 -c "$out/frozen.sha256"
shasum -a 256 -c "$out/confirm.sha256"
python3 -B -m unittest discover -s quality/review27
python3 -B -m quality.review27.report | diff - "$out/summary.json"
```

## Repeating the experiment privately

Follow the [preflight and guard rules](../../AGENTS.md#run-jetson-experiments-safely). Require exclusive access to idle verified boost. Use fresh private directories on both machines. Work from the Mac project root and keep the generated requests outside Git. Development requires the original private Round 25 fresh directory. The preparation step verifies the proposed answers against public hashes. The independent bank can run on its own.

```sh
umask 077
work=$(mktemp -d)
for phase in off short extend
do
    python3 -B -m quality.review27.prepare "$original" "$phase" > "$work/$phase.json"
done
python3 -B -m quality.review27.replicate > "$work/first.json"
```

Run one phase at a time. For each phase copy the corresponding request list to a new private directory as `requests.json` along with [client.py](client.py) and [run](run). Check the copied scripts, monitor and boost manifest against the frozen digests. From the Jetson runtime root in Bash, set `d` to the fresh relative directory name.

```bash
umask 077
sha256sum "$d"/{run,client.py,requests.json} boost.sha256 tune/monitor.py > "$d/manifest"
nohup bash "$d/run" > "$d/dispatch" 2>&1 </dev/null &
```

Verify exit zero, dispatch, telemetry, unchanged process, profile, loaded libraries, lock release, healthy chat and idle slot before continuing. Keep raw logs on the Jetson. Collect only `exit`, `guard.csv`, `rows.jsonl` and `answers.private` alongside each local private `requests.json`. Name this containing directory `$work/$phase`. Review every synthetic final answer before grading.

Collect **off**, **short** and **first**. The latter uses new tasks. Generate the review lists from its private outputs before grading those new tasks. Use **extend** only if the six Short reviews gain a solve over Off originals and lose none. Use **repeat_short** only if the complete Short reviews achieve a net gain. The **repeat** arm is the Off review of all 12 fresh answers.

```sh
python3 -B -m quality.review27.replicate "$work/first" 0 > "$work/repeat.json"
python3 -B -m quality.review27.replicate "$work/first" 512 > "$work/repeat_short.json"
```

Set `results` to a new private results directory. For each completed and inspected phase run the following, then pass that results directory to `python3 -B -m quality.review27.report`.

```sh
case "$phase" in
    off|short|extend) source_dir=$original ;;
    first|repeat|repeat_short) source_dir=$work/first ;;
esac
python3 -B -m quality.review27.grade "$source_dir" "$phase" "$work/$phase" "$results/$phase.json"
```
