# Round 70 · Reproducing the speed target

The live 32K boost server generated **5,647 tokens in 113.845 seconds** on the six development jobs, or **49.60 tokens/s**. From request start to response end the total was 119.91 seconds, or **47.09 tokens/s**. The [original result](../round16/README.md#final-matched-repeat) was 49.71 and 46.91 respectively. This checks the baseline before optimisation. The two runs used different server lifetimes and surrounding jobs.

| Three tasks per group | Generation tokens/s | Request tokens/s |
| --- | ---: | ---: |
| Stock, tiles, sphere | 51.24 | 48.87 |
| Calendar, runsort, quota | 47.74 | 45.09 |

[All six requests](../../results/2026-12-15/lab-70/control/rows.jsonl) used the coding route, 1,536-token allowance and zero cached prompt tokens. Hashes, stops, input and output lengths and draft counts match the reference. The [summary](../../results/2026-12-15/lab-70/control/summary.json) uses summed time and counts. Matching a known answer preserves its limitations. The [monitor](../../results/2026-12-15/lab-70/control/guard.csv) reached 47.031 °C and stayed above 2,076 MiB available.

## Six alternatives for one GPU calculation

We tested [six memory layouts and schedules](../../dot-experiment/hc70/PLAN.md) against the existing Q8 HC path. An [initial build](../../results/2026-12-15/lab-70/build/build.exit) failed because a cleanup variable collided with a CUDA check macro. We renamed the variable and repeated in a fresh directory with the same timing and selection rules.

[All 898,560 numerical comparisons](../../results/2026-12-16/lab-70/hc/probe.txt) passed across two seeds and both column counts. Mode 3 was fastest. The first seed reduced median time from 44.462 to 40.192 µs at four columns and 44.535 to 40.208 µs at five. The second seed gave 44.491 to 40.105 and 44.564 to 40.148 µs. No mode met the predeclared 10% reduction on both shapes. This operation accounted for about [4.2% of a previous kernel trace](../../dot-experiment/q814/README.md). Those microseconds alone cannot establish a gain in tokens/s. Keep the current implementation. The [probe](../../results/2026-12-16/lab-70/hc/probe.csv) was isolated. Both runs restored the original profile and verified a healthy service.

## Verify the evidence

Run from the source root.

```sh
d=results/2026-12-15/lab-70/control
shasum -a 256 -c "$d/reference.sha256"
python3 -B -m unittest discover -s jetson/speed70
python3 -B -m jetson.speed70.report "$d" | diff - "$d/summary.json"
python3 -B -m unittest discover -s dot-experiment/hc70
(cd dot-experiment/hc70 && shasum -a 256 -c inputs.sha256)
python3 -B dot-experiment/hc70/score.py results/2026-12-16/lab-70/hc/probe.txt
```

For another diagnostic use the [plan](PLAN.md) and [Jetson procedure](../../AGENTS.md#run-jetson-experiments-safely). Prepare a fresh temporary directory with `python3 -B -m jetson.speed70.bundle NEW_DIRECTORY`. Transfer its contents to a new directory beneath the runtime. Use the staged [guarded launcher](../../quality/decomp45/run) on idle boost. Retain measurements and telemetry only. The projection probe requires separate isolation.
