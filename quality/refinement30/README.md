# Round 30 · Does a clearer prompt help?

**Keep the original request.** On 12 new Python bugs, asking the same Qwen model to rewrite the description traded one correct repair for another and nearly doubled the total time. Appending its checklist cost more and lost a correct repair. Neither met the [criteria for another trial](PLAN.md). The separate Codex edits also lost a repair. One attempt per issue on this small set cannot establish whether clearer wording generally helps.

| Wording given to Qwen | Solved | Wrong | Format | Cutoff | Preparation | Answer + grading | Total | Fixes/hour |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 5/12 | 4 | 1 | 2 | — | 36.29 s | 36.29 s | 496 |
| Qwen rewrite | 5/12 | 5 | 2 | 0 | 40.02 s | 30.81 s | 70.83 s | 254 |
| Original + Qwen checklist | 4/12 | 5 | 2 | 1 | 48.24 s | 37.64 s | 85.88 s | 168 |
| Codex edit prepared offline | 4/12 | 6 | 2 | 0 | Excluded | 28.42 s | 28.42 s | 507 |

The [comparison](../../results/2026-12-13/lab-30/summary.json) charges all requests and automated grades, including failures. The two automated methods made 24 calls each. The other two made 12 each. Offline authorship, setup, private transfer and text inspection are excluded. The Codex row measures answering a supplied edit, so its rate omits the cost of obtaining that edit.

- **Replacement.** Ten answers changed. The rewrite of **returns_due** recovered a format failure and passed all 82 checks. But **bins_used** counted duplicate orders, as instructed by the rewrite, and fell from 82 to 50. No net gain.
- **Checklist.** Nine answers changed. The **overtime** answer followed the checklist's incorrect formula and fell from 82 to 60 checks even with the original in view. No new solves.
- **Codex edit.** Ten answers changed. The description retained the duplicate rule for **bins_used**, but the answer attempted arithmetic on a set and failed all 82 checks.

The median wait to first answer text, adding any preparation request, rose from **1.37 s** to **4.64 s** with replacement and **5.55 s** with a checklist. The offline edits took 1.32 s. Median solver prompt lengths were 215, 235, 326 and 205.5 formatted tokens respectively. Pooled generation rates, including preparation tokens and dividing by summed generation time, were 35.84, 37.13, 37.94 and 39.46 tokens/s. The workflows changed prompt lengths and outputs. Their rates describe these short requests only.

**A limit of the checks.** All 18 passing answers also passed [7,763 more inputs each](SECONDARY.md). A [later diagnostic](../../results/2026-12-13/lab-30/precision.json) exposed the same bug in all four **alerts** answers. With a one-day history, 9,007,199,254,740,995 rounds up to 9,007,199,254,740,996.0 in the floating-point mean. A rise of one then looks like a tie. Requiring that additional case would reduce each row by one solve, leaving the comparison unchanged. The table retains the frozen scores. Future tasks should include larger magnitudes and distinguish genuine ambiguities a user can resolve from untidy wording.

## What did Qwen change?

Two Codex agents inspected the 24 generated descriptions against the original wording before grading. All 24 stopped normally in the requested format. The [review labels](../../results/2026-12-13/lab-30/fidelity.json) flag **two of twelve rewrites and two of twelve checklists**. A single response can have several labels.

| Description | Issue | Finding |
| --- | --- | --- |
| Rewrite | bins_used | Changed the rule for repeated orders to pack each copy separately. Also invented handling of non-integers, outside the stated input domain. |
| Rewrite | visit_gap | Dropped the requirement to measure from the **most recent** previous visit. An older visit can make a frequent visitor look like a comeback. |
| Checklist | overtime | Changed a threshold per group of days into a threshold per day and supplied an implementation formula despite instructions to leave out solutions. |
| Checklist | returns_due | Said zero scans occupy positions and also told the solver to ignore them when counting positions. |

Two judgments deserve qualification. The campaign rewrite used Python indexing without repeating that positions start at zero. The restart checklist named positive readings as online and zero as offline, leaving negative readings implicit as the original did. We treated both as preserving the requirement. No tests, answers or fixes went into the model's preparation step. The formula came from Qwen itself.

## How we scored the repairs

The [12 issue descriptions](prompts.py) are synthetic. The [Codex edits](edited.py) were written from those descriptions before seeing any tests. In the automated arms, Qwen either replaced the whole issue description or appended a checklist to the exact original. Every solver received the same function stub, caller and one-line Python return contract for that task. The [request builder](prepare.py) alternated preparation order and balanced the four answer orders. We sent every generated description as returned, apart from outer whitespace. There was one answer per condition, with no retries.

All tasks used the same live 32K boost process, greedy seed 1, presence penalty 1.5, ordinary automatic drafting and standard prompt batching. Thinking was off. The limits were 160 tokens for preparation and 128 for the answer. The client checked zero cache hits, the edit route and no reasoning signal on every call.

The [primary grader](grade.py) required a normal stop, a valid one-line patch and all 42 function and 40 caller checks. All checks were hidden. An [independent implementation](test_independent.py) matched the 984 expected results and 93,300 additional small-domain reference comparisons before generation. We inspected the final synthetic replies as text before restricted execution on the Mac. A [secondary check](VALIDATION.md) covers successful answers separately.

Both guarded phases exited successfully. The [sanitized measurements](../../results/2026-12-13/lab-30/run.json) show a peak of 50.531 °C and minimum of 2,155 MiB available across 72 requests. After each phase we verified the original boost process and mapped libraries, healthy idle chat, released experiment lock and closed private port. No profile or service changes.

## Recompute the comparison without the model

From the repository root, verify the frozen files, cross-check the references and replay the comparison from the public measurements. Generated text stays private. The [grader](grade.py) checks the hashes of private inputs and responses. Public replay can reconstruct only the preparation, raw and Codex-edited prompts.

```sh
out=results/2026-12-13/lab-30
shasum -a 256 -c "$out/frozen.sha256"
shasum -a 256 -c "$out/secondary.sha256"
python3 -B -m unittest discover -s quality/refinement30
python3 -B -m quality.refinement30.report | diff - "$out/summary.json"
```

## Repeat privately

These tasks are now development data. Follow the [protocol](PLAN.md) and [Jetson preflight](../../AGENTS.md#run-jetson-experiments-safely). Require an idle, verified 32K boost server and exclusive access. From the Mac project root, prepare two fresh private directories.

```sh
umask 077
work=$(mktemp -d)
mkdir "$work/prep" "$work/solve"
python3 -B -m quality.refinement30.prepare > "$work/prep/requests.json"
```

Run **prep** and then **solve**, one phase at a time. For each phase transfer its private requests.json, [client.py](../review27/client.py) and [run](../review27/run) to a new private subdirectory of the Jetson runtime. Verify hashes after transfer. The reused client stores the arm label in its second field, originally called first_budget. Every actual reasoning budget is zero. From the Jetson runtime in Bash, set d to the relative name of that fresh directory and run the guarded client.

```bash
umask 077
sha256sum "$d"/{run,client.py,requests.json} boost.sha256 tune/monitor.py > "$d/manifest"
nohup bash "$d/run" > "$d/dispatch" 2>&1 </dev/null &
```

After each phase inspect the dispatch, guard, exit status, original server identity, profile, maps, health, idle slot, private port and lock release. Collect only exit, guard.csv, rows.jsonl and answers.private into the matching private Mac directory. Check the 24 descriptions against the [rubric](PLAN.md) independently of solve outcomes. Record labels by arm and task as in the [fidelity assessment](../../results/2026-12-13/lab-30/fidelity.json). Render the second phase from all preparation outputs without edits.

```sh
python3 -B -m quality.refinement30.prepare "$work/prep" > "$work/solve/requests.json"
```

After completing **solve**, inspect every synthetic answer as text before using the restricted Mac grader. Set results to a new private directory containing your fidelity.json. Never grade chat or timing responses.

```sh
python3 -B -m quality.refinement30.grade "$work" "$results/run.json"
python3 -B -m quality.refinement30.report "$results"
```
