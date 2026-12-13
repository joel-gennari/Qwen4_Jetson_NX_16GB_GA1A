# Adaptive prompt batching · live dispatch check

**Hypothesis.** The updated 32K session can change prefill on one request without a restart, leaving ordinary generation, Direct and long cached turns available. Compare the four edges of the 129–512 range, a repeated 513-token prompt, a 385-token chat request and the same input with the switch off. Calibrate the synthetic padding once against the actual template. Test the native API on a fresh 20K–30K input and a cached follow-up separately. These are functional checks, not speed trials.

Require the model to answer the short calculation correctly. Check exact token counts and returned batch counters, reject any reused prefix in the 128 arm and require at least 19,000 cached tokens in the long follow-up. Record answer checks separately on the long probe. Save only measured counters, timing and pass flags. The [client](check_batch.py) launches the [guarded session](README.md), starting from idle boost. Close the session, verify the guard, profile, hashes, lock and restored service even on failure. The normal service is unavailable for the duration of the check.

## 13 December 2026

All nine [live probes](../../results/2026-12-13/lab-29/helper/dispatch.jsonl) answered correctly. The four limits at 128, 129, 512 and 513 tokens were 1,024, 128, 128 and 1,024. Repeating the 513-token request reused 509 tokens. At 385 tokens the adaptive turn reused zero and the ordinary repeat reused 381.

A fresh 22,039-token input took 65.90 seconds to process. The follow-up reused 22,041 of 22,062 tokens and took 0.54 seconds to process. Both kept the normal 1,024 limit. Session startup took 24.58 seconds and restoration took 25.16 seconds, paid once for the session. The one-second guard exited cleanly, with at least 1,834 MiB available and a peak of 51.468 °C. Verified boost hashes, loaded libraries, chat health, released lock and closed test port.
