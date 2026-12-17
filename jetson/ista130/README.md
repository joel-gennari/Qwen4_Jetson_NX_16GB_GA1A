# Round 130 · Separate the five-token DFlash2 scheduler

The [host trace](../ista128/README.md) found graph construction and allocation in every draft and injection. Hypothesis — Keeping a separate scheduler and result objects for five-token DFlash2 drafting will let its graph survive the intervening device-row injection. Never bypass topology checks or reuse another graph's allocated splits. This can address a fraction of the measured 0.768 ms of repeated host work.

**Control** — Use the last accepted isolated ISTA CUDA library on both sides. Pin the existing shortlist engine, source revision, command lines and compiled inputs. First relink the unmodified objects and require the original shortlist binary digest. B changes only the context object, retaining the shortlist, sampler and mixed precision model objects. Keep the same 2K r6 single slot, Q8 depth four, cold prompts and greedy sampler. The original scheduler remains responsible for prompt, injection and target work. The private five-token scheduler uses the same backend handles and standard graph checks. Destroy its state on reserve, memory invalidation or context teardown.

**Decision** — Require actual five-token draft cache hits, the expected library maps and dispatch, clean guards and restoration, [Round 129](../ista129/README.md) long and edit criteria, and exact hashes, stops, signals and draft counts on all six specialist 512 repairs in both arms. Reject on any discrepancy or over 2% regression in either pooled thinking rate. Use AB, BA, AB. Never execute the answers. Report hit counts and memory separately.

**Rollback** — Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely), using only an idle owner and attached gateway. Stop at 75 °C or under 1,200 MiB available. No installed library or owner configuration changes. The isolated process owns the cache. Restore and verify boost72, r88, SSH, lock, slot, ports and gateway on exit.

## How the isolation works

The [private linker](link.py) checks the engine revision, context source and header, command lines, original link inputs and the three previously modified objects. It requires that relinking those objects produces a byte-identical control. It builds a private context source in the experiment directory without editing the engine checkout. The candidate changes one object in libllama. The [four-row CUDA library](../ista129/README.md) stays identical across arms.

The [scope guard](cache.inc) swaps scheduler, graph results and active result pointer together. Its lifetime includes output retrieval, with restoration on early returns. The second scheduler uses the original backend handles, ordering and copying callbacks. It has separate allocations and runs the native can_reuse checks on every pass. [Activation](activate.inc) requires the DFlash selector, a linked context, one sequence, five token-only inputs, no output requests, no training, no pipeline and graph reuse enabled. Prompt injection, other shapes and the target use the original path. The cache is per context in the private process and assumes its normal serialized decoding. Reserve, successful memory update preparation and teardown invalidate it. Before disposal it synchronizes the secondary scheduler.

The counter records eligibility and increases in the context's graph reuse count within the five-token scope. It covers all requests including smoke and edits. It measures host graph reuse. CUDA graph executions and overlap require separate evidence.

## Reproduction

From the checkout run the ista and portability suites and `python3 -B -m unittest discover -s jetson/ista130`. The C++ scope test uses mock resources and an exception. Use `python3 -B -m jetson.ista130.bundle "$scratch/run130" ista129` for the selected CUDA control. Follow the [paired run procedure](../ista116/README.md) including a new private directory under the runtime, external idle checks, detached guarded launch, exit verification and restoration. The candidate requires an identical pinned build tree. The runner checks the timing and specialist hashes before advancing. Never copy engine objects, sources, build commands or logs into evidence.

Collect the same files as [Round 129](../ista129/README.md) plus cuda.txt and each numbered .hits file. Keep the directory named for the actual trial above pairs. Use `python3 -B -m jetson.ista130.report "$pairs"` for a reviewed copy. For this run the engine receipt is [qualification.txt](../../results/2026-12-18/lab-130/ista130/pairs/qualification.txt) and the matching CUDA receipt is [cuda.txt](../../results/2026-12-18/lab-130/ista130/pairs/cuda.txt).

## 18 December 2026 · Retain the isolated scheduler

[Paired results](../../results/2026-12-18/lab-130/ista130/pairs/summary.json) · [Project progression](../../ista/progress.py)

| Workload | Generation A → B | With requests A → B | Seconds including requests A → B |
| --- | ---: | ---: | ---: |
| Long code | 45.39 → 45.94 | 43.22 → 43.72 | 131.54 → 130.04 |
| Specialist 512 | 40.24 → 40.74 | 34.43 → 34.81 | 107.86 → 106.68 |
| Edits | 56.93 → 57.48 | 36.60 → 36.89 | 15.30 → 15.18 |

Long pairs won 45.84 → 46.26, 45.01 → 45.77 and 45.22 → 45.70 tokens/s. The pooled gains were 1.21% generation and 1.16% with requests. Long generation cost fell from 82.955 to 81.960 ms per pass. Median first text 1.002 → 1.000 seconds. The thinking pairs also all improved. No change in answer hashes, prompt and generation counts, routes, finishes, proposal counts or the three passing edit ASTs. There were no cutoffs.

Across the three B arms the draft scheduler reused 926/945, 839/857 and 805/822 graphs, 97.94% combined. The measured change in pass time exceeds the sum of the two graph setup means in the earlier trace. Workloads, timing noise and instrumentation differ. Do not attribute every microsecond to allocation. The control relink matched the installed engine byte for byte. Startup was 25–27 seconds. Minimum available 1,446 MiB overall and 1,521 MiB on B. Peak temperature 48.031 °C. Both profiles, original r88 service, slot, lock, SSH and gateway verified after restoration.

For future isolated trials keep both pinned libraries together. A 2K single-slot result does not qualify the 32K service. Recheck all earlier specialist answers before extending the comparison.
