# Can Qwen fix a bug without a menu?

**On independent tasks the conditional retry solved 14/24, up from 10/24.** It used 12 extra requests and roughly 50% more measured time. Use it when a correct answer on the current problem matters more than finishing the most tasks per hour. This experiment changes the request and the decision to retry. The weights and everyday chat behavior are unchanged.

Each task contains a short Python function with a broken return expression, a precise requirement, two public examples and separate hidden cases. Qwen writes the replacement. No choices or constrained decoding. Only a normal stop with a single return statement, exact output types and values on **all** cases, and no input mutation earns a solve.

## Method

- [First screen](PLAN.md) on 12 functions. Both prompts included the broken return expression. Adding two examples kept the score at [10/12](../../results/2026-12-12/lab-18/development/summary.json) and took 19.72 s vs 17.68 s. Retrying only on a public failure also solved 10, in 21.29 s. Both variants capped the whole refund sum in addition to each transaction. The plain bit-count answer used Python's valid `bin`, absent from the restricted worker. Its NameError is a grader limitation. The example version got the bit test wrong. No reason to promote either method.
- [Fresh implementation](REWRITE.md) with the available Python tools listed in both prompts. Compare one repair to a maximum of two attempts. On failure of either public check, try again from the specification, a blank expression and the two checks. The retry sees neither the broken expression nor the rejected answer. If both fail the public tests, stop and request review. A passing public check never replaces the need for independent tests.
- The unused 16-task bank called `confirmation` in the first plan became part of the new development screen, alongside 24 harder cases. The combined comparison was specified before those model runs. Report both components so task difficulty stays visible. Treat a function as one observation, regardless of its number of checks.

## Measurement and review

The Jetson ran the existing 32K boost profile. Every prompt used the edits route, thinking Off, greedy sampling, seed 1, presence penalty 1.5, a 128-token output limit and a 90-second timeout. Each pair alternated order. Both answers were collected for measurement, even when the policy would skip the second call. The proposed retry costs are sums of measured requests selected during replay. Grading includes all visible and hidden cases, even for a failed initial repair. Human review, cold model load, file transfer and between-request delays are excluded. Any solves/hour figure is an extrapolation from these short functions.

Only public prompts reach the board. The collector checks route, cache, finish and reasoning signal on every reply. A one-second guard protects the client. Review the synthetic final answers as text first. Only the dedicated [restricted grader](../README.md) may run reviewed test functions. Never use this process for project code or arbitrary completions. No automatic execution in chat. The worker can reject valid Python. Inspect individual case labels including NameError before interpreting a strict score.

The manifests bind prompts, tasks, reference tests and collection code. Public records retain answer hashes, request timings, grading time and case outcomes with the two public checks first. Raw replies and server logs stay outside Git. The reports can be rebuilt from those verdicts. Independently regrading requires fresh answers.

From the repository root run the following to replay and check the records.

```sh
python3 -B -m unittest discover -s quality/repair18
for manifest in quality/repair18/*.sha256; do shasum -a 256 -c "$manifest" || exit 1; done
python3 -B -m quality.repair18.report development
python3 -B -m quality.repair18.report confirmation complexity
python3 -B -m quality.repair18.single line
python3 -B -m quality.repair18.single replication
python3 -B -m quality.repair18.diagnostic
```

## Try the two prompts

For a short Python return expression, put a job like this in a local file outside the checkout. Use JSON arrays for positional arguments. Each example pairs the inputs with an expected integer, boolean or string.

```json
{
  "name": "parts_needed",
  "parameters": ["items", "size"],
  "spec": "Return the number of boxes needed for nonnegative items and positive box size.",
  "broken": "items // size",
  "examples": [[[7, 3], 3], [[0, 4], 0]]
}
```

Run these from the repository root with the appropriate path to the file. The helper only prints text. Add `--api` to print the tested streaming request body for `/v1/chat/completions`. The API body specifies the model settings. Other clients may apply their own defaults.

```sh
python3 -B -m quality.repair18.assist < "$HOME/job.json"
# Only after the first answer fails a check, start a new chat with this prompt.
python3 -B -m quality.repair18.assist --retry < "$HOME/job.json"
```

Review the proposed change before testing in an isolated environment. If the second attempt fails either example, stop and inspect the failure. For a candidate that passes both, check independent cases and the surrounding project's tests. The helper does not send data, inspect your project, run generated code, or retry automatically.

## Results of a fresh implementation

| Trial | First pass | With one retry | Request seconds | Grading seconds | Cutoffs across calls | Public passes failing hidden tests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [16 simpler bugs](../../results/2026-12-12/lab-18/confirmation/summary.json) | 10 | 11 | 35.05 → 42.84 | 0.42 → 0.53 | 1 → 1 | 2 → 2 |
| [24 harder bugs](../../results/2026-12-12/lab-18/complexity/summary.json) | 10 | 14 | 57.91 → 95.20 | 0.56 → 0.82 | 2 → 3 | 1 → 2 |
| [Combined](../../results/2026-12-12/lab-18/rewrite.json) | 20/40 | 25/40 | 92.96 → 138.04 | 0.98 → 1.36 | 3 → 4 | 3 → 4 |
| [Same 40, newline stop on retries](../../results/2026-12-12/lab-18/line/summary.json) | 20/40 | 25/40 | 92.96 → 134.07 | 0.98 → 1.36 | 3 → 3 | 3 → 4 |
| [Independent 24, newline stop](../../results/2026-12-12/lab-18/replication/summary.json) | 10/24 | 14/24 | 61.60 → 92.34 | 0.57 → 0.88 | 3 → 3 | 2 → 3 |

One of the five gains replaced an invalidly formatted answer. The other four corrected real logic errors. The model chose the last maximum-sum window in a tie, applied the right digit weights, measured grid distance separately along each axis and decoded the mask from the correct end. The extra cutoff on the ranking problem disqualified the original method. A new [one-line trial](LINE.md) reissued all 17 eligible retries. The ranking answer stopped at a newline but used a disallowed lambda, so it stayed unsolved. The method kept all five gains. The new false pass was a minimum-gap expression that failed when all house numbers were identical.

The paired reports use `examples` for the standalone second prompt. Only `retry` measures the conditional policy. The newline development report omits a standalone score because the other 23 second requests were never scheduled. The API helper now sets a newline stop only on the second request. For other clients the exact behavior depends on their stop settings.

### Independent replication

The first repair and the standalone rewrite each solved 10 of the 24 new tasks. They solved different problems. The standalone rewrite fixed four and lost four, including an audio timing calculation. Using two public checks to decide when to retry kept all ten first-pass solves. The policy spent 36 requests and 1,729 generated tokens, compared with 24 requests and 1,164 tokens on the first pass. Median time including grading rose from 2.30 to 3.44 seconds. Solves per measured hour fell about 7% despite the higher score.

- Three behavioral gains corrected the total payable after a discount, excluded equal ages from a pair count and supported wildcard matches without requiring a literal match. A fourth recovered a cutoff when counting students who passed.
- Seven tasks still needed review after two attempts. Three more passed the visible checks but failed hidden ones. One of those came from a retry that failed on an empty list. The checks cannot certify general correctness.
- An independent agent wrote three [extra cases](stress.py) per task without seeing model replies or grades. The handwritten references passed all 72. The [secondary check](../../results/2026-12-12/lab-18/replication/extra.json) applied the 42 relevant cases to the 14 credited answers. All passed. This diagnostic was separate from selection and timing.

The original 40 tasks were used to develop the rule. The 24 independent tasks are the main evidence. This is a small, single-seed trial on synthetic one-expression bugs. Multi-file edits, IDE sessions, real projects, training changes and general benchmark scores remain untested.
