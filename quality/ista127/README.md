# Round 127 · Matched drafting on specialist repairs

Hypothesis — The lower acceptance on Round 126 repairs may come from the reasoning portion of replies. Hold the six used specialist prompts, 1,024 total tokens, greedy seed, presence penalty, cold cache, route, R124 libraries and depth four fixed. Compare Off against 512, alternating first condition by task in one server. Request stream timing counters in both arms. If available, use changes in cumulative proposed and accepted counters to locate complete verification passes within reasoning and visible output. Leave mixed, unmatched or incomplete intervals unclassified. Discard text and save only visible answer digests, counters and flags.

Require both digit smokes, correct routing, input parity with the frozen prompts (allow the native thinking template), all six thinking answer hashes, counts and proposal totals matching Round 126, no new thinking cutoffs and full dispatch. Report Off delivery separately. Inspect whole-request yield even if intermediate counters are unavailable. This diagnostic is neither an independent solve test nor a speed qualification. No generated code execution.

Use the [guarded procedure](../../AGENTS.md#run-jetson-experiments-safely) on idle boost72 and the attached gateway, 2K r6 batch 128. Require the pinned R124 receipt and confirmed owner restoration. Abort at 75 °C or under 1,200 MiB available. Discard the child, restore the unchanged service and verify the gateway, profile, lock and SSH.

## 18 December 2026 · Thinking reduces accepted proposals

[Summary](../../results/2026-12-18/lab-127/acceptance/summary.json) · [Request counters](../../results/2026-12-18/lab-127/acceptance/1.jsonl)

| Same six specialist prompts | Off | 512 |
| --- | ---: | ---: |
| Draft tokens accepted / proposed | 782 / 960 | 2,621 / 4,344 |
| Acceptance | 81.46% | 60.34% |
| Tokens per verification including the target token | 4.258 | 3.413 |
| Generation ms / pass | 84.02 | 85.53 |
| Generated tokens / s | 50.98 | 39.97 |
| Including requests, tokens / s | 28.97 | 34.35 |
| Total elapsed request seconds | 35.48 | 108.08 |

Acceptance fell on all six repairs. The 512 runs reproduced every earlier graded answer and draft count, including one failed scheduling repair. Neither arm hit a cutoff. The Off responses are ungraded. Off generated 1,028 tokens vs 3,713 with thinking, so prefill takes a larger share of its request time. These single-pass diagnostics with extra streaming counters cannot qualify an engine speedup. Preserve the 512 accuracy control.

The stream exposed a cumulative counter at each of 877 verification steps on five thinking replies. Of these, 701 steps carried reasoning only (53.50% accepted) and 171 carried visible answer text only (88.89%). Five were unclassified. On slot_ids, step accounting did not reconcile. Its 836 proposals are included only in the whole-request comparison. Labels refer to the deltas delivered with each counter. Streaming can buffer text across verification boundaries. No token content or event sequence is retained.

Of 701 reasoning steps, 532 accepted at least one draft, 404 at least two, 311 at least three and 253 all four. Under a fixed-prefix approximation the fourth contributes 253 / (701 + 1,500) = **11.5%** of tokens. Three proposals would need that much less time per pass to break even. A fifth could add at most the same proportion if always right after four matches. The corresponding share in visible answers was **18.2%**. A depth change can also alter earlier choices, verification shape and the next starting position. These calculations do not measure a new depth. Keep four until an alternative covers the specialised kernels and passes answer parity.

The guard recorded 1,545 MiB minimum and 47.375 °C peak during inference. Both exits, SSH, boost72, r88, ports, lock and gateway checks passed.

Run `python3 -B -m unittest discover -s quality/ista127` and `python3 -B -m quality.ista127.report results/2026-12-18/lab-127/acceptance`. For a repeat use the [Round 126 procedure](../ista126/README.md#reproduce-parity), substituting quality.ista127 and fresh directories.
