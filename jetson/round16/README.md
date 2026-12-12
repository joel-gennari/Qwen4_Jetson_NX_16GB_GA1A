# Round 16 · promotion comparison

## Decision fixed before comparison

Test the package a user would get. A uses the previous 32K boost with T7, Q8 DFlash2 depth three and the stock template. B uses the [qualified reuse build](../../dot-experiment/group15/README.md), four proposals and [limited output reminders](../contracts16/README.md). This comparison cannot attribute the overall change to CUDA alone. Both use the same MAXN power state, IQ1_M weights, batch 1,024, graph chunks of 512, shortlist, compact sampler, r6, thinking off, temperature 0, seed 1 and zero cached prompt tokens.

- First require exact server rendering on 15 probes, the original strict calendar JSON check and a manually reviewed module-level quota function with the right signature and per-event behavior.
- Alternate AB, BA, AB on the [two trios](../round12/pairs.py). For each trio require ≥1% faster pooled generation, higher tokens/s including request time and at least two of three faster cases. Pool tokens over summed seconds. Check total wait separately since depth changes answer length. The promotion criterion is an improvement over T7. The wider 50 tokens/s goal remains a separate measure.
- Retain short coding and edit throughput within 2% or better, three matching edit trees, all expected routes, no new truncations or syntax failures and ≥1,850 MiB available. Require all three named functions with correct parameters and all three raw JSON answers. Never execute timing answers.
- Grade [separate frozen requests](../../quality/round16/README.md) after review. Require all quota checks, retain each T7 solve and allow no additional format failures or cutoffs. Report misses and wait times separately. No speed credit from the quality requests.
- If checks fail, retain T7. Isolated trials restore the prior serving state before any promotion. Stop at 75 °C or under 1,200 MiB available. Require a healthy live server and a replay of the fixes after deployment or revert.

## Historical procedure

Use a private copy of the pre-promotion T7 runtime with T7 selected and the original boost manifest. Follow [preflight and isolation](../../AGENTS.md#run-jetson-experiments-safely). Copy run and trial16.py beside [compare.py](../round11/compare.py), [pairs.py](../round12/pairs.py), [isolate](../round12/isolate) and [cases.py](../../quality/round16/cases.py) in round16. Install the builder and probe in sibling contracts16. Generate round16/contract.jinja from the original template. Launch detached from the runtime root with a fresh directory each time, first with bash round16/run OUTPUT screen and then with a new OUTPUT and compare. Inspect exit files, hashes, telemetry and the restored service between trials. Keep generated text and logs private.

## Evidence and replay

Collect only the numbered CSV, exit and JSONL files, exit, mode and template.sha256 in sibling screen and compare directories. For libraries.txt retain just the numbered verified digest lines from each dispatch log. Keep the probe receipt in screen/template-check.txt. Inspect the quota reply as text, record scope and verdict against its SHA-256 in screen/review.json, and require the same response in the comparison.

Review the two private .quality files first. Use `python3 -B jetson/round16/analyze.py DIRECTORY --reviewed PRIVATE` on the Mac to write grades.json once. Pass the compare directory as DIRECTORY. Strict quality status comes from this file. The generic benchmark client's correct field uses Python equality and is insufficient to check JSON element types. The report reads saved scores by default and never needs model text to replay the result.

```sh
python3 -B -m unittest discover -s jetson/round16
out=results/2026-12-12/lab-16/compare
python3 -B jetson/round16/analyze.py "$out" | diff - "$out/summary.json"
```

## JSON follow-up

The first comparison lost an exact array to an object wrapper. Retain the original result and treat those six questions as development cases from here on. Compare [fixed system messages](json16.py) in one [guarded depth-four session](run-json16) at identical settings. Require the control to reproduce. Choose the first 6/6 variant, or if none qualifies, the best that passes the original three, keeps every T7 and first candidate solve, and introduces no format errors. Break ties in declaration order. No per-question routing, generated answer rewrites or score changes. Recheck the complete package against T7 with fresh array questions reserved for confirmation. Require the previous speed and quality criteria, including no lost solves on the new checks. Roll back to T7 if unsuccessful.

For the guidance test copy json16.py and run-json16 alongside trial16.py and use `bash round16/run-json16 OUTPUT` with the same guarded detached procedure. Collect json16.private outside Git. From the repository root run `python3 -B jetson/round16/json16.py --score PRIVATE_FILE` to retain only labels and hashes. Reject the run on route, cache or control mismatch.

Repeat the screen and comparison in a fresh runtime subdirectory. For the confirmation comparison include [holdout.py](../../quality/round16/holdout.py) beside cases.py. The script pins its digest before generating, adding four questions after the independent requests. Include holdout.sha256 in the evidence. Keep the same T7 control, ordering, token limits, quota reminder and exact JSON checker. Recompute from the new rows rather than splicing responses into the failed run.

## Correctness results · 12 December 2026

[The first trial](../../results/2026-12-12/lab-16/compare/summary.json) improved pooled generation by 14.67% across six long requests. It passed the two original checks but lost rotation. The [guidance screen](../../results/2026-12-12/lab-16/json/score.txt) reproduced all six earlier digests. Six variants passed five of six. The first qualifying variant, pilot4, asks the model to check boundaries and return only the requested JSON array. Its wording applies to the same requests as before.

| Check | T7 | First candidate | Revised |
| --- | ---: | ---: | ---: |
| Independent Python functions | 4/4 | 4/4 | 4/4 |
| Independent function inputs | 32/32 | 32/32 | 32/32 |
| Earlier independent JSON | 1/3 | 1/3 | 2/3 |
| Fresh JSON after selection | 3/4 | Unused | 3/4 |

The revised build retained every T7 solve. Each build missed the filtered list of squares. On the new stable sort question, both returned equal-magnitude values in the wrong order. T7 also added Markdown. Both returned the other three fresh answers exactly. This small suite does not establish correctness on arbitrary code.

The independent quota prompt did not trigger the reminder. Both builds handled all 14 cases, including invalid inputs returning None. For the original quota library, the reviewed candidate response returns one boolean per event and raises on invalid input. Its ordering check needs a replayable list, as annotated. Only the separate, reviewed functions ran inside the restricted Mac grader. The original timing responses were inspected as text.

## Final matched repeat

[Timing and decision](../../results/2026-12-12/lab-16/confirmation/compare/summary.json) · [Restricted scores](../../results/2026-12-12/lab-16/confirmation/compare/grades.json) · [Prompt and quota checks](../../results/2026-12-12/lab-16/confirmation/screen/)

| Workload | T7 generation | Revised generation | T7 wall seconds | Revised wall seconds |
| --- | ---: | ---: | ---: | ---: |
| Original three | 45.07 | 51.37 | 66.03 | 64.07 |
| Newer three | 41.73 | 47.83 | 66.43 | 56.30 |
| Pooled longer tasks | 43.38 | 49.71 | 132.46 | 120.37 |
| Six short tasks | 43.21 | 48.07 | 50.04 | 44.64 |
| Three edits | 57.16 | 57.53 | 14.05 | 14.01 |

Generation is in tokens/s. The six longer tasks generated 5,461 and 5,647 tokens respectively. All six generated faster. The net elapsed saving was 12.08 seconds. Each case ran once per build in this comparison. Long coding including request overhead rose 41.23 → 46.91 tokens/s. The aggregate speed gain includes the effects of changed answers. All three edits matched and groups and bisect hit the existing 512-token cap on both builds. The separate quality requests that both solved took 16.79 → 16.16 seconds.

The revised build peaked at 48.13 °C with at least 2,181 MiB available. The first three tasks cleared 50 sustained generation tokens/s. The newer three and the full pool fell short. Require a new workload for claims about fresh coding tasks.

To reproduce the final report, use the same replay command with `out=results/2026-12-12/lab-16/confirmation/compare`.

## Live deployment

[Boost](../profile.boost) now selects the qualified build. [Four live replies](../../results/2026-12-12/lab-16/live/live.jsonl) reproduced their approved digests, token counts and routes. [All 15 template renders](../../results/2026-12-12/lab-16/live/render.txt) matched. The live checks verify deployment only. Use the paired repeat above for speed. To return to the previous 32K server, stop idle chat and select `./Qwen4.command --t7`. See [setup](../../SETUP.md).
