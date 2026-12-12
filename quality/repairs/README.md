# Code repair across three languages

The [plan](PLAN.md) froze 12 problems and 62 hidden checks before inference. Each task asks for three changes to supplied source. At each gap the model chooses one of three fragments. The result is a three-letter patch ID. The [fixture generator](freeze.py) tested **all 324 combinations** of hand-written fragments locally in Python, C++17 and Node before the first model call. One patch per problem passed every case. The model receives just the [source and menus](tasks.py). No generated text is executed.

| Language | Two files | Diagnosis | Other tasks |
| --- | --- | --- | --- |
| Python | Pagination with tied timestamps | Duplicate webhook delivery | Run-length encoding, weighted scheduling |
| C++ | Circular log indexing | Negative time buckets | Bit-field extraction, sliding window |
| JavaScript | Partial updates with inherited fields | Out-of-order completions | Default values, LRU eviction |

## Results on 32K boost · 2026-12-12

**Full solved six tasks in each pass. Short solved three. Off solved none.** Off broke the three-letter format ten times, leaving only two patches to grade. Both failed at least one check. The small sample and high rate of format errors limit what these scores tell us about open-ended coding.

| Setting | Solved / 12 | Invalid replies | Failed checks | Unscored / 62 | First valid content, mean seconds | Total seconds, first / repeat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Off | 0 | 10 | 4 | 53 | 1.43 | 69.93 / 69.07 |
| Short | 3 | 4 | 14 | 22 | 15.58 | 182.47 / 181.00 |
| Full | 6 | 3 | 5 | 16 | 26.46 | 316.95 / 313.98 |
| Manual replay | 4 | 5 | 6 | 26 | 26.57 | 275.24 / 272.40 |
| Auto replay | 4 | 2 | 15 | 11 | 19.30 | 221.00 / 219.10 |

First-content means use the first pass. The [repeat](../../results/2026-12-12/lab-08/repeat.jsonl) matched all 19 valid patch IDs and all 17 format failures in the [first pass](../../results/2026-12-12/lab-08/first.jsonl). Invalid text was discarded, so we cannot compare its wording. All 72 requests stopped normally and had the expected reasoning signal. Peak sampled temperature was 50.53 °C. The minimum available memory was 2,054 MiB.

The [frozen rule](../../chat/thinking.py) selected Short eight times and Full four times. It saved 30.27% and 30.22% of total wait but lost the Python run-length encoding and C++ sliding window solutions in both passes. It failed the retention criterion. Leave automatic selection experimental. The [summary](../../results/2026-12-12/lab-08/summary.jsonl) includes token counts and missed cases.

## How to read the data

A valid patch must be three uppercase A/B/C letters, apart from surrounding whitespace, and finish normally. A malformed reply becomes `null`. We discard explanations and reasoning. The strict format can hide correct ideas in longer answers. This study measures choosing edits and following a machine-readable contract. The [earlier Python study](../README.md) measures writing functions from scratch.

A solved task passes all its checks. A missed check is a wrong result from a valid patch. Unscored checks are behind a format failure or cutoff. Time to first content is the first nonblank final-answer chunk, averaged over valid replies only. Wall time includes every request, including invalid answers. The script checks for a separate reasoning signal and records total tokens. It cannot verify exact internal budget consumption. Templates add one extra input token with thinking off.

## Reproduction

On the Mac, from the repository root, use Python 3.10+, Node with Object.hasOwn and a C++17 compiler. Inspect the hand-written programs first. Regenerate the lookup table before any inference and compare without overwriting the frozen version.

```sh
shasum -a 256 -c quality/repairs/frozen.sha256
python3 -B quality/repairs/freeze.py | cmp - quality/repairs/key.json
python3 -B -m unittest discover -s quality
```

Use an idle, qualified 32K boost server. Follow the [preflight and guard rules](../../AGENTS.md). Copy only `tasks.py`, `run.py` and `live` into a fresh directory under the Jetson runtime. In that runtime, set `out` to the relative directory name. Run each phase separately with `phase=probe`, then `phase=first`, then `phase=repeat`.

```sh
umask 077
nohup bash "$out/live" "$phase" >"$out/$phase.log" 2>&1 </dev/null &
```

Before continuing, inspect the log, zero exit status, thermal CSV, library verification, response count and reasoning signals. The guard covers the client. Keep other requests off the slot. Copy the two scored JSONL files into a fresh Mac directory. To reconstruct the [recorded results](../../results/2026-12-12/lab-08/) locally, run the following command.

```sh
python3 -B quality/repairs/report.py results/2026-12-12/lab-08
```

The report checks input digests and order. It looks up failed one-based [case numbers](fixtures.py) in the frozen table. Manual and automatic policies reuse measured rows. Reversing each task's order checks repeatability on the same inputs. The two passes still represent 12 distinct questions.
