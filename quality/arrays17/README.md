# Exact Python results on boost · 12 December 2026

[Predeclared comparison](../IMPROVING.md#next-local-comparison) · [Cases](cases.py) · [Independent references](test_cases.py)

Compare the deployed Off and native Low modes on 24 fresh single-turn tasks. Each category has six examples and leads with each mode three times. Only the user message goes to the model. The boost template adds a [reminder](../../jetson/contracts16/README.md) to Off on these requests. Low has a different header and no reminder, so this compares the whole modes. Greedy seed 1, presence penalty 1.5, no prompt reuse, 3,072 total tokens, 1,536 reasoning allowance for Low and 90 seconds per request. Stop on deadline or a broken stream. Exclude server wake and template probes from request time.

Score exact ordered integer lists only after a normal stop. A fence, wrapper, boolean or float fails the format check. Discard explanations, malformed text and reasoning. Keep a signal for reasoning, timing, route and parsed integer lists. One invocation per task and mode. Solves per hour extrapolates from the summed wall seconds for all requests in each arm, including failures. A higher solve rate on short expressions does not establish a higher real patch rate.

## Follow-up rules

Use the first 24 prompts for development after scoring Low. Repeat Off in every pair and check that its parsed results reproduce. Test a [llama.cpp grammar](run.py) for signed integer arrays only with thinking disabled. It permits empty arrays and repeated values, with no hints about correct length or order. Leave the token cap unchanged. Test zero presence penalty separately to see whether repeated numbers and punctuation become easier to emit.

For both screens require at least two more exact answers, no lost Off solve, no additional format failures or cutoffs and more solves per hour. If both pass, select more solves and then less wall time. Use the [16 additional prompts](replication.py) once for the selected candidate only, with the same gates. Keep unqualified changes out of the serving profile. A narrow answer constraint cannot serve as a general coding default.

## Reproduce

From the source root run `python3 -B -m unittest discover -s quality/arrays17` and `shasum -a 256 -c quality/arrays17/frozen.sha256`. The historical Low comparison used the client in commit `db10771`. The shared runner now takes a required candidate argument. To replay recorded results without inference, use the matching candidate and directory.

```sh
base=results/2026-12-12/lab-17
python3 -B -m quality.arrays17.report low "$base/arrays" | diff - "$base/arrays/summary.json"
```

For a new measurement, follow [Jetson preflight and restoration](../../AGENTS.md#run-jetson-experiments-safely). Use an idle, hash-verified boost installation and a new private directory under the runtime root. Copy the files listed in [the manifest](frozen.sha256) there with their relative paths intact. Put a copy of the manifest and [live](live) at the top of that directory as well. From the Jetson runtime root, set `out` to its relative directory name. After checking the wrapper matches its hashed copy and no other requests are active, run one candidate at a time.

```sh
umask 077
set -C
cmp "$out/live" "$out/quality/arrays17/live"
nohup bash "$out/live" grammar >"$out/dispatch" 2>&1 </dev/null &
```

Use `low`, `grammar` or `zero` for development, adding `--replicate` only for a selected candidate. Inspect dispatch, the zero exit receipt, the one-second guard and restored service. The guard stops the client only. Collect just exit, guard.csv, rows.jsonl and frozen.sha256 into a fresh local directory. Pass the candidate, directory and same replication flag to the report module. Never collect the server log or private prompts.

## Development results

| Paired run | Exact answers | Wrong values | Format failures | Wall seconds | Median / worst seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Off control for Low](../../results/2026-12-12/lab-17/arrays/summary.json) | 4/24 | 14 | 6 | 47.90 | 1.28 / 14.29 |
| Native Low | 1/24 | 1 | 22 | 83.82 | 3.34 / 6.42 |
| [Off control for grammar](../../results/2026-12-12/lab-17/grammar/summary.json) | 4/24 | 14 | 6 | 47.03 | 1.25 / 14.12 |
| Off with integer-array grammar | 7/24 | 17 | 0 | 29.79 | 1.25 / 1.74 |
| [Off control for zero penalty](../../results/2026-12-12/lab-17/zero/summary.json) | 4/24 | 14 | 6 | 47.06 | 1.25 / 14.13 |
| Off with zero presence penalty | 7/24 | 12 | 5 | 44.25 | 1.27 / 10.48 |

Low signaled reasoning on all 24 requests but only returned two valid integer lists. Its single success came on a question Off missed. The grammar fixed three formatting misses and left 17 incorrect lists. Zero penalty also gained three, including the sliding window and batch sums where Off dropped the final value. One formerly valid wrong array became malformed. All controls reproduced the same parsed outcomes and token counts. The [selection script](selection.py) chose grammar on total time. The savings are concentrated in a few slow failures, with similar medians.

## Independent replication

[16 fresh pairs](../../results/2026-12-12/lab-17/replication/summary.json) gave both modes **5/16** on the same five questions. Off produced two invalid replies and nine wrong arrays. Grammar returned 16 valid arrays, 11 incorrect. Both modes missed every tie example. Total wait fell 21.64 → 20.04 s, with median 1.23 → 1.25 s and worst 2.51 → 1.63 s. No cutoffs occurred in any round 17 array trial. A syntactically correct array can still be wrong. Reject the grammar as a general quality improvement.

```sh
base=results/2026-12-12/lab-17
python3 -B -m quality.arrays17.report grammar "$base/grammar" | diff - "$base/grammar/summary.json"
python3 -B -m quality.arrays17.report zero "$base/zero" | diff - "$base/zero/summary.json"
python3 -B -m quality.arrays17.selection "$base"
python3 -B -m quality.arrays17.report grammar --replicate "$base/replication" | diff - "$base/replication/summary.json"
```

The next [code repair experiment](../feedback17/README.md) tests a different use of constrained decoding. It restricts patch choices to those that pass a new public example, then grades on independent checks.
