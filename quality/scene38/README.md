# Child holding a kite → child holding a light

**Keeping the child saved 20.77 seconds after a three-minute decision.** Replacing the prop took 12.98 s on average, compared with 33.75 s to regenerate the child and light together. That is **62% less generation wait after correction** and about **10% less time from the original question**. Neither output passed the full correctness check. The figures measure model requests only.

## How much was reusable?

We fixed the pose and grip position up front. Qwen4 on the Orin NX 16 GB generated scene data for a trusted Three.js page. Qwen supplied all 21 child parts in 35.22 s and the kite, string, tail and handle in 20.95 s. The first draft was ready after **56.17 s**. It then waited about 124 seconds. At **180.10 s** the driver forced the choice to change to a light. It kept the entire child, dropped every kite part and requested three lantern parts. No rejected answer was inserted into any prompt.

| Time after changing direction | Pair 1 | Pair 2 | Pair 3 | Mean | Output tokens per request including thinking |
| --- | ---: | ---: | ---: | ---: | ---: |
| Only the light | 13.08 s | 12.93 s | 12.93 s | 12.98 s | 433 |
| New child and light | 33.93 s | 33.64 s | 33.67 s | 33.75 s | 1,295 |

There was one real three-minute wait. The first light response arrived at 193.18 s. We then repeated the cold comparison in alternating order on the same slot. The estimated full redraw arrival at 213.75 s adds the mean generation time to the decision deadline. The three outputs per method were identical within each method. This is one illustration. The [record](../../results/2026-12-13/lab-38/run.json) and [summary](../../results/2026-12-13/lab-38/summary.json) separate repeats and tasks.

**The initial split cost 21.16 s extra.** A single request for the original child and kite took 35.02 s. With a late decision that extra work fit inside the wait. On an early confirmation the user could have waited longer. Adding the two stages and the correction gives about 69.15 s of requests for the split approach vs 68.77 s for two complete generations. The benefit here came from moving useful work earlier. The comparison gave Qwen the part boundary and the hand coordinates for free. An automatic planner might misidentify the boundary or need more time to find it.

## What failed

- Both provisional parts and the single-request kite scene passed the structural checks. Each light-only call omitted the outer array brackets. Each full redraw mixed object labels with array values. Both correction methods scored **0/3** against the [strict requirements](PLAN.md).
- A separate [syntax diagnostic](report.py) restored missing brackets on the light and converted the malformed row delimiters on the redraw. All six then passed the structure and grip checks without changing a number. This was developed after inspection. The first child and the repaired light contain no kite parts.
- Visual inspection in Three.js exposed a detached right hand in both versions and a misdirected kite string. Our offline viewer lets the user toggle arm and string alignment derived from the named endpoints. That adjustment is outside the measurements. The shared approach also preserved a mistake. No generated JavaScript ran, and the private scene payloads stay outside Git.

**Decision** — keep likely-answer drafting for chat and Cline. Try shared parts next where interfaces can be checked independently. Require schema validation, geometric checks and a final review before treating a scene as correct. Compare fresh tasks with early and late decisions and full planning costs. This example does not establish a general salvage rate for three minutes of coding.

## Verify

The [driver](client.py) used 32K boost, 512 thinking tokens within 3,072, greedy seed 1, one request at a time and cold caches throughout. Every call showed thinking and a normal stop. The one-second live guard reported at most 50.812 °C and at least 2,099 MiB available. Verified the same idle boost process, libraries, lock release and health. For a private repeat use a fresh directory and the [guarded live procedure](../review27/run) with the client, a manifest and an idle qualified board. Check exit and dispatch logs. The report takes a private run directory to validate inert data and produce a sanitized record. With no argument it replays aggregate measurements only.

```sh
out=results/2026-12-13/lab-38
shasum -a 256 -c "$out/frozen.sha256"
python3 -B -m quality.scene38.report | diff - "$out/summary.json"
python3 -B -m unittest discover -s quality/scene38
```

The [viewer source](viewer/main.js) uses Three.js 0.183.2 and esbuild 0.25.12. The [bundler](view.py) accepts only the reviewed study’s private answers by hash. To reproduce with those answers, install both dependencies in a temporary directory outside Git and run `python3 -B -m quality.scene38.view PATH_TO_SCENE_PRIVATE DEPENDENCY_DIRECTORY NEW_HTML_FILE`. The resulting local file includes the validated geometry and the Three.js license. Drag to rotate, compare Kite, Light and Redraw, and turn off alignment for the original geometry. Keep generated payloads and bundles out of Git.
