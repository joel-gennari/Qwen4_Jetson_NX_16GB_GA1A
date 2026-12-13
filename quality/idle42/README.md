# Idle review on the Jetson

**The light bulb helped on simple format errors. It missed every error in a separate set of 20 earlier Qwen project answers.** Try [Idle review in the browser](../../chat/README.md#idle-review) for an extra warning. Keep testing the result.

## What happened after the answer

We took eight hand-written JSON replies from [Round 41](../idle41/README.md). Three already passed. We used the live Jetson to simulate a user requesting Short reviews and accepting every suggestion. The browser itself never applies a change.

| Choice | Correct out of 8 | New fixes | Regressions | Model requests | Added request time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Keep the original replies | 3 | — | — | 0 | 0 s |
| Ask for Short review on every reply | 4 | 2 | 1 | 8 | 104.76 s |
| Ask only on a 💡 and include the evidence | **7** | **4** | **0** | **4** | **22.65 s** |

All four flags identified missing or incorrect keys, invalid punctuation or extra prose. The remaining mistake swapped two values under valid keys. Both workflows missed it. Reviewing everything also changed one correct answer to a wrong one. All model requests completed with a reasoning signal. Times exclude the first answer, the 15-second delay, user decisions and grading.

**Did the evidence help?** The two workflows also changed the order of question and source text. We ran a [follow-up control](CONTROL.md) on the four flagged cases, alternating which version came first. Keeping the prompt structure fixed, an empty evidence object gave 3/4 in 49.49 s. Including the warning gave 4/4 in 22.40 s. It gained one solve on a trailing comma case. One other case took longer with evidence. These repeated examples share a single layout and answer pattern. We cannot assign the full difference in the table to the warning or predict a general speedup.

## Where it fell short

We checked hashes and replayed the 20 original GA1A Short answers from the [project comparison](../projects39/README.md) without corrections or test labels. The detector got only each question and its answer. It stayed quiet on all 15 correct replies **and all five incorrect replies**. Structural checks cannot infer which requirement takes priority or reliably spot a plausible but wrong file or value. The earlier benchmark scores are unchanged.

A simulated follow-up at second 14 cancelled the job before the 15-second check. In [six paired HTTP checks](../../results/2026-12-13/lab-42/interruptions.json), a new request finished while we deliberately blocked the local checker. It returned no stale findings. With 40 and 12,000 character follow-ups, the largest increase in full mock response time was 0.59 ms. This tested the helper lock with a mock model. Live first-token latency, cache displacement and cancellation across clients remain unmeasured. The browser, Cline and raw API can reach the same Jetson slot independently. Keep background inference disabled.

## Method and records

The [plan](PLAN.md) required retaining every manual solve. We did. We graded both paths and both integer values, rejecting duplicate keys. We never executed generated text. The [client](client.py) alternated order on matching pairs using the existing 32K boost, IQ1_M, temperature zero, seed 1, no prompt reuse and Short thinking (512 within 2,560 tokens). The [control client](control.py) imports the first client as `original`. Both used the [guarded launcher](../review27/run). Across both runs the highest temperature was 49.562 °C and minimum available memory was 1,967 MiB.

[Grades and timings](../../results/2026-12-13/lab-42/run.json) · [Summary](../../results/2026-12-13/lab-42/summary.json) · [Control](../../results/2026-12-13/lab-42/control.json) · [Remaining gates](../IDLE_REVIEW.md#decide-whether-to-continue)

Replay the public scores from the repository root. Original answers stay private.

```sh
out=results/2026-12-13/lab-42
# The idle timer changed after Round 42. Check the original helper at its recorded revision.
grep -v '  chat/idle_review.py$' "$out/frozen.sha256" | shasum -a 256 -c -
test "$(git show 97df5b9:chat/idle_review.py | shasum -a 256 | cut -d' ' -f1)" = "$(awk '$2=="chat/idle_review.py"{print $1}' "$out/frozen.sha256")"
shasum -a 256 -c "$out/control.sha256"
python3 -B -m quality.idle42.report | diff - "$out/summary.json"
python3 -B -m unittest discover -s quality/idle42
python3 -B -m unittest discover -s chat -p 'test_idle*.py'
```
