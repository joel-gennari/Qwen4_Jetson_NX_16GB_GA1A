# Round 128 · Host preparation around the 40 KiB transfers

**Hypothesis** — In the [Round 125 GPU capture](../ista125/README.md), 2.61 ms per interval before two uploads fell outside recorded CUDA runtime calls. Check whether this tracks work after the draft selector returns, setting up the target batch, preparing model inputs, rebuilding a graph, replaying the verified batch on the draft context or waiting for the scheduler. The GPU copies themselves averaged 0.0141 ms for all three uploads.

**Control** — Reuse the [Round 124](../ista124/README.md) library, 2K context, physical batch 128, Q8_0 depth four, r6 coding route, fixed request and normal server shutdown. Change only host instrumentation. Compare the first stock request of the same block and its smoke against [the original receipts](../../results/2026-12-18/lab-124/ista124/pairs/1.jsonl), including cold input, answer hashes, draft and acceptance counts, dispatch and mappings. No changes to engine sources, GPU kernels, proposal policy or owner service configuration.

**Decision** — Require all guards, both exits, control parity, at least 20 complete draft-to-draft intervals with at least 20 selector, target processing, target microbatch and target input markers and at least 20 resolved transfer sites per direction. Check the phase counts, transfer multiplicities and unwind cost before interpreting any interval. Missing markers disqualify attribution. Use the largest repeatable interval as a lead for a separate paired trial. This probe cannot establish a speedup or how much of a host interval overlaps GPU work.

## Reproduce

From the checkout root run the local checks and assemble the bundle outside Git.

```sh
python3 -B -m unittest discover -s jetson/ista128
python3 -B -m jetson.ista128.bundle "$scratch/ista128"
shasum -a 256 "$scratch/ista128/inputs.sha256"
```

The manifest SHA-256 is `febbcc766ecc865621c989a47d252439054112ee89676452cf5aa4097d3f80a1`. The host test compiles the actual recorder and forwards synthetic arguments to a stub runtime. ELF enumeration is simulated on the Mac. The restricted replay on Linux is required to validate CUDA symbol interposition and stack resolution.

Follow the [idle-device procedure](../../AGENTS.md#run-jetson-experiments-safely). Preserve active editor, terminal and gateway work. Place the bundle in a fresh owner-only directory directly under the runtime. From the runtime root use `nohup bash ista128/run trace >ista128/launch.log 2>&1 </dev/null &`. This inherits the [Round 125 checks](../ista125/bundle.py), lock and restoration trap. Compile the wrapper and reduce the trace under separate one-second guards after stopping the idle reference. Only the isolated server child receives LD_PRELOAD and ISTA128_TRACE. Never export either to a shell. The launch checks the trace mapping as well as the pinned libraries and weights.

**Rollback** — Stop at 75 °C or below 1,200 MiB available. The trap restores the original model, releases the lock and restarts and checks the gateway. Verify SSH, profiles, manifests, maps including r88, idle 32K slot, owner gateway, lock and port 18094 independently after exit. On failure keep private logs for diagnosis and retry only in a new directory after confirming restoration. No installation or production preload is needed.

Keep events.private, window.private, compiled library and logs off Git. The private recorder includes timestamps and module-relative code offsets. It records no pointers to model data, buffer contents, file paths, tensor names, prompts, outputs or sampled IDs. Review host.json privately before copying. Copy only host.json, verify.csv, build.csv, 0.csv, reduce.csv, 0.json, 0.jsonl, 0.exit and exit to a fresh evidence folder. Validate before saving summary.json.

```sh
python3 -B -m jetson.ista128.report "$trace" > "$trace/summary.json"
```

## What the boundaries mean

The pinned CUDA library imports cudaMemcpyAsync from libcudart.so.12. The [wrapper](trace.cpp) forwards all arguments and return values. It records only the 40,960-byte host-to-device and device-to-host copies. A short backtrace runs **after** submission. Timing also covers the speculative entry points, llama_process, the selector getter, microbatch processing, graph construction and allocation, input preparation, graph launch and selected synchronization calls. The pinned shortlist library has ELF jump slots for the intercepted C++ methods. Check their signatures, mangled symbols, jump slots and loaded paths again before using a different build.

The recorder buffers up to 131,072 spans and 4,096 stacks of 24 frames in process memory. No file output during generation. Private offsets are relative to one of five known executable modules. At shutdown [the reducer](analyze.py) uses addr2line on those binaries, allowing only known function labels and per-run ordinal site IDs in the aggregate. The [workstation verifier](report.py) rejects unexpected fields and unresolved captures.

- The recorded window excludes smoke and startup. Require one instrumented request thread. Count whole intervals from a common_speculative_draft entry to the next. These host boundaries differ from the GPU radix markers in Round 125.
- `draft` is the speculative draft call. `selector` is the llama_get_embeddings_nextn getter inside it, which can include waits. `target` is an independent llama_process call. `inject` is common_speculative_process, including work replaying the verified batch. `outside` labels operations outside those boundaries. The phase follows actual nesting.
- For each phase, `up1`, `up2` and `down1` are ordinal matching transfers. Check patterns for different paths. Site IDs label unique stacks within this one process. Unknown symbols stay `other`. No buffer identity can be inferred from size alone.
- Compare `selector_return_to_draft_return`, `draft_return_to_target`, `process_to_ubatch`, `ubatch_to_inputs` and `up1.from_inputs` to partition preparation. Inspect `build` and `alloc` **inside** microbatch preparation. The same approach applies to draft and injection calls where present.
- `after_readback_submission` starts after unwinding the immediately preceding matching readback. It does not assert device completion. `after_sync` and `after_graph` measure from the last recorded return of that kind within the interval. A graph launch can return long before the GPU finishes. Other copies and ordinary kernel launches are outside this probe.
- Means and medians are per observed span, in microseconds. Counts can differ by branch. These spans overlap. Never add nested times. Wall time includes scheduling and waits. Thread CPU time can include spinning. The `unwind` span estimates the stack walk cost, excluding the smaller overhead of other hooks. Compare controls separately without instrumentation.

## 18 December 2026 · Graph preparation repeats every pass

[Host timing](../../results/2026-12-18/lab-128/trace/summary.json) · [Earlier GPU timeline](../ista125/README.md)

All 290 complete intervals took the same path. The draft submitted a 40 KiB upload through the graph scheduler and a 40 KiB readback from decode. The target then submitted two 40 KiB uploads from the same scheduler call site. This identifies the host paths. Buffer identities remain unknown. The unmodified stock and digit answers, prompt and generation counts, proposal counts and routes matched. Mean host cycle time was 83.844 ms. The stack walk cost 20.858 µs per transfer. No throughput inference from timings under instrumentation.

| Host work | Occurrences | Mean wall time per occurrence, µs |
| --- | ---: | ---: |
| Selector getter including waits | 290 | 6,584.9 |
| Getter return to end of drafting | 290 | 4.8 |
| Draft return to target entry | 290 | 63.2 |
| Target input preparation | 290 | 575.5 |
| Target graph build / allocate | 6 each | 2,150.6 / 3,539.7 |
| Draft graph build / allocate | 290 each | 206.0 / 445.0 |
| Injection graph build / allocate | 290 each | 47.3 / 70.2 |

The selector getter consumed just 86.2 µs of thread CPU per call. Its elapsed time overlaps device work. Moving the decisions after it to CUDA offers little direct saving. Host preparation deserves a separate experiment. In the pinned source, token drafting and device-row injection require different graph inputs. The active scheduler owns the allocated splits. Preserve the graph checks and keep distinct schedulers if caching the paths separately. The combined 0.768 ms per cycle is an upper estimate of removable host work. Removing all of it from 83.404 ms at the same yield would only project 45.56 tokens/s. Target input work and draft yield remain separate leads.

The monitored capture peaked at 46.5 °C and stayed above 1,767 MiB available. All four guarded stages, SSH, 32K boost72, r88, gateway, lock and port checks passed. No owner settings changed.
