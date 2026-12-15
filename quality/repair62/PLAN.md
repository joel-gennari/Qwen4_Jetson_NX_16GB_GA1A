# Round 62 · Decision rules before inference

15 December 2026. Keep 32K boost and all published scores unchanged. Use separate private bundles, the idle-service lock, one-second guard, 75 °C ceiling and 1,200 MiB floor. Restore the prior chat and verify hashes and health after each session. Never execute a timing answer. Retain only compact results in Git.

## Delivery

Grade only complete replies. Accept a bare choice or one choice inside a [listed wrapper](../response_format.py). Keep the original strict choice score separate. Check known formatting failures on IQ1_M in a separate replay. For authored code accept one plain or fenced Python function with the requested signature. Reject ambiguity, additional top-level statements, prose and truncation. Confirm plain and fenced functions in the restricted grader before device tests.

## GPU throughput

Hypothesis A to B is that the existing custom SM87 backend accelerates IQ2_XXS. A uses the pinned stock CUDA library only, B uses the group15/full library. Keep all other boost libraries and Q8 draft depth four. C changes only B's startup depth to three in case the different expert mix favours narrower batches. All use one 8K slot, batch 1,024, 512-node graphs, greedy seed 1, presence penalty 1.5 and cold coding route. Use the same three [generation prompts](speed.py), thinking off, up to 192 tokens. This measures a prefix, not task completion. Run ABC, CBA, ABC, combining adjacent runs of the same configuration. Verify loaded libraries, startup answers and routes.

Compare generated tokens over summed generation time, request throughput, individual pairs, acceptance and guard samples. Require 1% more pooled generation, higher request throughput and two of three faster prompts. Require equal stops, token counts, hashes and draft counts for an exact CUDA speedup. For depth three also require matching text and stops to use it for this trial. If either result is uncertain, retain qualified boost at depth four. Never infer a model quality improvement from speed.

## Authored repairs

Hypothesis is that IQ2_XXS solves more fresh two-file Python repairs at equal settings. Use the [frozen 12 projects](test_cases.py), each with a requested helper, a supplied caller and one checked public example. Each model gets one independent first attempt per task in the same order. Use IQ1_M first, IQ2_XXS second. Match runtime, input counts, evidence and cache policy. Use Short 512 within 3,072 total and the 8K coding route for both. Hold depth at four unless the timing test qualifies depth three, then match it on both models. Ignore timing prompts and choice tasks when grading repairs.

Review every visible implementation privately before using the [restricted Mac grader](../grade.py). No imports or external libraries. Only a normal finish, one complete implementation of the requested signature, a passing public example and **every** hidden helper and caller check passing count as a solve. Require unchanged inputs. Report accepted plain versus fenced code, malformed answers, wrong behaviour, unsupported operations and cutoffs separately. Do not repair, extract a preferred implementation, rerun or give feedback. Compare gained and lost solves, false confidence from the example, elapsed request seconds, grading time, generation rate and available RAM. Verified solves per hour covers model requests plus sandbox grading. Exclude launch, transfer and human inspection. One block per model gives descriptive timing only. Require more verified solves and comparable productivity before proposing a broader trial. No default change without independent confirmation and context requalification.

## Diagnostic added after reading IQ1_M replies

The first model used the standard string method `islower()` on two tasks. The original sandbox disallows this operation even though the problem allows strings. Preserve the primary grades. For a separate post hoc report, repeat sandbox grading of **both** sets of unmodified, previously reviewed functions with just this one method added. Keep all examples, hidden checks, delivery rules and first attempts fixed. No new model calls or selection between candidate functions. Show any change separately.
