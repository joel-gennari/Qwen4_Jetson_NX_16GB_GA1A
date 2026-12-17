# How far to take Qwen4 on the Orin NX

16 December 2026 · GA1A 1.4 · boost72 · Orin NX 16 GB · MAXN

**Keep the current Jetson Linux installation.** Package GA1A for a compatible JetPack installation first. Measure how much time each verification pass takes and how many tokens it delivers. These two numbers explain the observed variation across the six long coding requests. [Explore the trade-offs offline](performance.html) by opening the file in a browser. The calculator reads no files and sends no requests.

## Where the time went

[Round 73](jetson/stock73/README.md) used one warm model, a 32K slot, six short uncached prompts, long Python outputs, greedy sampling and thinking off. The timing client streamed over loopback. The results exclude startup, LAN, editor and tool time. All six outputs parsed. Functional correctness was untested.

| Stage | Six requests | What changing it would affect |
| --- | ---: | --- |
| Input over a hypothetical 1 Gbit/s link | 0.029 ms for the six JSON bodies | Payload serialization only. Wi-Fi, round trips, headers, TLS and queues cost extra. The benchmark never crossed the router. |
| Process 711 prompt tokens | 7.149 s | Median time to first visible text was 1.262 s per request, overlapping prompt time. Halving prompt time alone would take request throughput from 49.28 to 50.86 tokens/s. |
| Generate 5,647 tokens | 107.422 s | 52.57 tokens/s or 19.02 ms per output token. This includes work inside the engine on both CPU and GPU. |
| Remaining elapsed time | 0.023 s | Difference between client and server timers. Streaming overlaps generation. This difference cannot measure Linux overhead. |
| Total measured request time | 114.594 s | 49.28 output tokens/s including prompt processing. |

Reconstruct the 3,631 input bytes with [the six long jobs](jetson/stock73/bundle.py), [request settings](jetson/stock73/measure.py) and [JSON serializer](quality/stock35/client.py). Divide bits by link speed. For long coding sessions, also measure prefix reuse. In a [different 25K conversation](quality/snapshot52/README.md), restoring a displaced slot cut the median detour from 72.62 to 5.44 seconds. That isolated experiment says nothing about sustained generation speed.

## One pass through the model

The small DFlash2 model proposes four tokens. Qwen4 evaluates five positions together and emits one token plus the accepted prefix of the four proposals. Each request also has one initial token. The average below divides total generation time by pass count. It includes drafting, verification, sampling, transfers and waits. A separate GPU trace is needed to time individual operations.

| Coding request | Generation ms per pass | Draft accepted | Output tokens/s |
| --- | ---: | ---: | ---: |
| stock | 73.63 | 622 / 792 | 56.31 |
| calendar | 73.55 | 704 / 1,000 | 51.94 |
| tiles | 73.59 | 808 / 1,048 | 55.55 |
| runsort | 72.93 | 588 / 892 | 49.93 |
| sphere | 73.43 | 892 / 1,268 | 51.98 |
| quota | 73.06 | 563 / 856 | 49.76 |

Use [Round 73](results/2026-12-16/lab-73/) boost0 through boost2 for timings. Join [Round 72](results/2026-12-16/lab-72/comparison/) arms 1, 2 and 5 by case for accepted counts, which Round 73 omitted. All six answer hashes, prompt lengths, generated lengths and proposal counts match. In each row, output equals one initial token plus proposals divided by four plus accepted proposals.

- 5,856 proposals ÷ 4 = 1,464 passes. Qwen4 accepted 4,177 proposals (71.33%). The other 1,679 did not become output. Rejecting a proposal does not refund the whole pass.
- 6 + 1,464 + 4,177 = 5,647 outputs. The effective yield including initial tokens was 3.857 per pass. Generation time was 107,421.818 ms ÷ 1,464 = 73.376 ms per pass.
- At the same pass cost, four perfect proposals would deliver about **68.14 tokens/s** in steady state. Even perfect acceptance needs a pass of 50 ms or less for 100 tokens/s. At today's effective yield it would need 38.57 ms. Neither is a hardware limit.

## What the hardware has to move

The [NVIDIA memory specification](https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-orin/) and [clock table](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html) give a nominal peak of 128 bits × 2 transfers × 3.2 GHz ÷ 8 = **102.4 GB/s** shared by the system. At today's rate that allows at most 7.51 GB transferred per pass or 1.95 GB per emitted token. The 10.83 GB [main weight file](QUALITY_AND_SSD.md) is not read in full for each token. Only selected experts run. The separate mapped table accesses rows on demand.

For the **routed expert matrices alone**, the [inventory](portability/baseline.json) gives 40 active layers, 8 of 256 experts per position, 3 projections per expert and 2,048 × 512 weights per projection. Five positions require about 5.03 billion multiply-accumulates (10.07 billion arithmetic operations, counting multiply and add separately) before unpacking, scaling and other work. The advertised peak AI operations per second describe a different mix of instructions.

An [earlier route trace](dot-experiment/reuse13/README.md) saw about 24 distinct experts per layer out of 40 assignments. It used a different build and an earlier quota prompt. Using 24 uniformly across formats is an illustration. Each projection has 4,096 blocks of 256 weights. Across the 120 main matrices there are 16 IQ1_M, 72 IQ2_XXS, 24 IQ2_XS and 8 IQ2_S, with [56](dot-experiment/iq13/iq1.cuh) and [66, 74, 82 bytes](dot-experiment/down71/test_down71.py) per block respectively.

| Assumption about weight fetches | Payload per pass | Time at peak bandwidth |
| --- | ---: | ---: |
| Read each of 40 assignments separately | 1,324 MB | 12.93 ms |
| Read each of 24 distinct experts once per layer | 794 MB | 7.76 ms |

Multiply 4,096 × (16 × 56 + 72 × 66 + 24 × 74 + 8 × 82) bytes by the assumed fetch count. These are logical byte counts. Caches and [existing expert reuse](dot-experiment/group15/README.md) may already remove reads. Memory transactions can also move extra data. The 5.17 ms difference describes two hypothetical access patterns. Neither row accounts for the draft model, shared weights, attention, state, activations or writeback. Memory and computation overlap. Use the slower of byte transfer and compute time for an ideal overlapping stage, then account for dependencies. Subtracting 7.76 ms from 73.38 ms would mislabel useful work as waste.

## What could move the rate

For the new four-proposal trace use [Round 83 scenarios](ga1a_os/PROFILE.md#what-could-move-5257-tokenss). The original estimates below retain the historical assumptions used by the calculator. Each row starts at 52.57 tokens/s and changes one assumption unless explicitly combined. The calculator uses the same 1,464 passes and six initial tokens. Use these scenarios to size tests. The effects overlap, so keep the rows separate.

| Change | Assumption | Generation tokens/s |
| --- | --- | ---: |
| Improve the IQ2 down projection again | Save 20% of the 8.86 ms isolated estimate below | 53.87 |
| Reduce draft computation | Cut its time by 25% if the older 8.60% share holds | 53.72 |
| Reduce host preparation | Remove every gap around two uploads if the older 3.12% share holds | 54.26 |
| Improve draft selection | Accept 80% with unchanged pass cost | 57.30 |
| Speed up target verification | Cut its time by 10% if the older 84.44% share holds | 57.42 |
| Raise GPU clock to the Super ceiling | Half the pass scales perfectly from 918 to 1,173 MHz | 58.98 |
| Improve both drafting and GPU work | 80% acceptance and 4 ms less per pass after all costs | **60.60** |
| Remove all gaps between adjacent graph launches | Older 0.104% share holds | 52.62 |
| Remove all GPU idle gaps | Older 5.99% share holds, including the smaller gap rows | 55.92 |
| Minimal Linux or bare metal | No controlled OS comparison. Neither change can claim the idle gaps. | Unknown |

**What we actually saved.** The last [GPU change](jetson/speed71/README.md) took generation from 113.707 to 107.506 seconds at identical output, saving **4.24 ms per pass** (49.66 → 52.53 tokens/s). The separate [synthetic kernel probe](dot-experiment/down72/README.md) gives 8.86 ms by summing the selected 24-distinct median times across 24 XS, 8 XXS and 8 S layers and averaging both seeds. That estimate is useful for sizing a test. The [Round 83 in-model trace](ga1a_os/PROFILE.md) subsequently measured 9.142 ms for these kernels in a 77.134 ms pass.

The [old three-proposal timeline](jetson/round11/README.md) sampled one request for three seconds. Its phase labels were inferred. CPU waits mostly overlapped GPU work. Even the all-gaps example leaves the kernels unchanged, so it cannot bound a redesigned engine. Super needs a [different flash configuration](POWER.md) and the same nominal memory clock applies.

## What remains after the signed release

The [17 December recheck](jetson/speed94/README.md) measured 52.51 generation tokens/s on the control. At the same yield, reaching 60 takes a saving of **9.16 ms per pass**. The faster four-row build recovered 0.89 ms, about a tenth of the gap. It missed the independent caller requirement and stays isolated. The [measured kernel shares](ga1a_os/PROFILE.md) came from a separate earlier trace.

| Lever | Evidence so far | Remaining uncertainty or action |
| --- | --- | --- |
| Interface and input | Three whole-file document edits spent 9.9 ms total on counting and capacity. Explicit passages saved 6.65 seconds by reducing input and output. | Keep exact counts and full-file review. Test longer, context-dependent edits separately. |
| Prompt cache | [Round 88](jetson/prefix88/README.md) kept 606 tokens on a 630-token typing edit. [Round 83](ga1a_os/PROFILE.md#long-inputs-and-first-text) measured 55.6 and 77.7 seconds for fresh 20K and 28K requests. | A cached repeat cannot establish a faster cold prefill. Measure cold processing separately. |
| Target GPU work | Verification was 84% of a partial trace. [Down projections](jetson/speed71/README.md) and grouped gate/up have paired results. | Next profile the 30 single2048 calls and generic Q5_K path by shape. Together they took 10.67 traced ms. Even a 10% cut there saves only about 1.07 traced ms. |
| Proposals | Both builds accepted 71.33%. At control cost the model needs about 85.08% to sustain 60. | Measure acceptance by position outside code and the draft cost of every change. Keep target decisions fixed. |
| Host, memory and OS | All gaps in the partial trace totalled 5.25 ms. The [activity replay](jetson/load86/README.md) measured 95.27% GPU activity on boost72. | Attribute the two 40 KiB transfers before changing synchronization. Actual DRAM traffic and mapped page stalls remain unresolved. No hardware counters, Super flash or clean minimal-OS comparison in this trial. |

## Generated Computers on the Orin NX

17 December 2026 · Source review only · No Jetson trial

**Keep boost72 and the host worker.** The [Tom’s Hardware article](https://www.tomshardware.com/tech-industry/artificial-intelligence/developers-build-an-open-source-os-that-runs-ai-agents-inside-an-nvidia-gpu-gcpu-ditches-cpu-round-trips-to-run-bash-git-and-python-in-vram-claims-sandboxes-130x-faster-than-on-a-cpu) describes [GCPU](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/README.md). Both GCPU and the [3090 project](HARDWARE.md#what-the-3090-demo-establishes) try to reduce host work. The 3090 demo boots its own inference system. GCPU starts under Linux and uses CUDA to keep a scheduling loop, model operations and supported tools on the GPU. It also offers a [standalone sandbox](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/Makefile#L72-L76) without model weights.

### What the headline measures

The [benchmark loop](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/bench/sandbox_scale_bench.py#L205-L245) runs the same short `grep` and `awk` pipeline 1,000 times. GCPU creates one workspace before timing. The CPU starts a fresh Bubblewrap sandbox every turn. The [A100 results](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/bench/sandbox_scale_results.json) show 0.720 vs 93.959 seconds, or 130.5×. That includes different startup costs and no model generation. In the same file, 100 sequential encrypted GPU Python and SQLite jobs took 12.771 seconds versus 12.029 for unencrypted host jobs. The [eight-slot result](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/docs/SANDBOX_BENCHMARK.md) measures a different level of concurrency.

The distinction matters for GA1A. The [standalone shell entry point](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/sandbox/csrc/sbx_sandbox_gpu.cu#L830-L844) copies each command to the GPU, launches a single CUDA thread, synchronises and returns the result to the host. Plugging that library into our worker would retain a host round trip per command. The integrated engine can keep the loop on the GPU.

Even inference results vary by hardware. For one Qwen4 FP8 stream with three speculative tokens, [the A100 and H100 comparison](https://github.com/Generated-Computers/GCPU/issues/2) reports +34.8% and −14.9% respectively against each machine’s vLLM control. Neither comparison uses our IQ1_M model and DFlash2.

### What fits in 16 GB

- **Full engine.** [Upstream setup](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/docs/QWEN4_SETUP.md) uses Linux x86-64, CUDA 12.8, vLLM and an 80 GB A100. Its 60 GB checkpoint is a download size. Even just the [35B core](HARDWARE.md#which-qwen4-fits) at one byte per weight exceeds the board’s memory. The [Arm64 SM87 board](HARDWARE.md) runs [JetPack 6.2.2 with CUDA 12.6](https://developer.nvidia.com/embedded/jetpack-sdk-622). Changing the GPU build target alone cannot supply a compatible inference backend.
- **Sandbox alone.** [Tegra shares physical DRAM](https://docs.nvidia.com/cuda/archive/12.6.3/cuda-for-tegra-appnote/index.html) across CPU and GPU. Synchronisation and copies still cost time. The [Round 86 low point](results/2026-12-16/lab-86/guards.json) left 2,037 MiB available, only 837 MiB above our [guard](AGENTS.md#run-jetson-experiments-safely). This is historical headroom, with no guarantee of a successful allocation.
- **Forks.** The [scale test](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/bench/sandbox_scale_bench.py#L105-L136) keeps a parent and 128 children alive. Each [fork](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/sandbox/csrc/sbx_sandbox_gpu.cu#L790-L804) requests [buffers](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/sandbox/csrc/sbx_sandbox_gpu.cu#L531-L551) for 16 MiB of file data, 16 MiB of scratch space and four [4 MiB buffers](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/sandbox/csrc/sbx_sandbox_gpu.cu#L136-L137). That is at least 129 × 48 = **6,192 MiB** before metadata, stacks and CUDA overhead. Copy-on-write saves copying unchanged files. It still reserves space for each session. One small workspace warrants separate sizing.

### What to borrow

1. **For generation, locate the host waits first.** The [GCPU graph](https://github.com/Generated-Computers/GCPU/blob/f4ea772a83f02f9bb60258597f6b72281426c1a6/core/csrc/engine.cu#L2544-L2587) uses conditional loops available in [CUDA 12.6](https://docs.nvidia.com/cuda/archive/12.6.3/cuda-c-programming-guide/index.html#conditional-graph-nodes). Our [partial trace](ga1a_os/PROFILE.md) spent 84% of a pass verifying proposals. Even removing all 5.253 ms of gaps per 77.134 ms, assuming the same proportions and yield on the [52.51 tokens/s control](jetson/speed94/README.md), gives only 52.51 ÷ (1 − 5.253 ÷ 77.134) ≈ **56.35 tokens/s**. This optimistic scenario cannot attribute those gaps to the CPU. Trace the two 40 KiB uploads before moving any decision onto the GPU.
2. **For coding jobs, measure time per verified change.** Our [worker](ga1a_worker/README.md) already checks proposed text without launching a shell per step. A [three-edit run](quality/worker68live/README.md) took 13.025 seconds including 8.297 seconds of generation. The remainder includes prompt processing, CLI and restart time. Measure those separately from checks and workspace operations. If the latter are significant, compare a warm host worker with one small GPU workspace on identical synthetic checks and rollback, timing cold starts separately. Require matching outputs and isolation, lower end-to-end time and safe memory before pursuing a port. Keep approvals, file writes and recovery on the host.
3. **For alternative fixes, share the original and generate on demand.** A [CPU replay on 14 used repairs](quality/ista113/README.md) took microseconds to branch in memory. ISTA needed the expensive thinking pass only once in the three-attempt policy. Most of the saving came from skipping model calls. Keep the original immutable, test each candidate separately and reserve independent checks before review. This trial replaces a single helper and measures no filesystem or GPU sandbox.

The [fresh ISTA repair comparison](quality/ista114/README.md) exposed a limit of the branch policy. Both models passed the early checks with an incorrect ranking fix. ISTA specialist 512 solved five of six on its own, compared with four after branching. Prioritise independent checks before paying for more attempts.

On the [optimised ISTA build](jetson/ista125/README.md), three 40 KiB uploads took 0.014 ms per pass in total, while the gaps preceding two of them took 2.785 ms. Of that, 2.607 ms fell outside recorded CUDA runtime calls. The [host capture](jetson/ista128/README.md) resolved one draft upload and two target uploads through graph scheduling. Only 4.8 µs elapsed from selector return to draft return. [Caching the draft graph separately](jetson/ista130/README.md) raised long generation by 1.21% with identical answers. This separate 2K measurement cannot establish the cause of the earlier GA1A gaps.

## What to measure next

1. Keep the current installation as control. Follow the [device procedure](AGENTS.md#run-jetson-experiments-safely) for any repeat. The [four-proposal profile](ga1a_os/PROFILE.md) leaves sampling, host work, memory traffic, cache misses, mapped faults and sustained clocks unresolved. Separate prefill from decode. Record only aggregate counters. Compare against unprofiled runs.
2. Test one change at a time on identical inputs, alternating at least three pairs. Require faster generation and request throughput with output parity for kernel changes, independent coding checks, no edit regression and safe memory and temperature. Restore the previous build after each test.
3. For distribution, build a removable package for a qualified JetPack installation. Separate the model manifest, board-specific binaries and service configuration from the portable API and worker. Verify install, restart, upgrade and uninstall on a second clean system before claiming a reproducible appliance.
4. [NVIDIA minimal Linux](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/RootFileSystem.html) is a separate image option for a later deployment test. Compare boot-to-ready time, idle RAM, loaded headroom, sustained speed and recovery against the existing headless setup. Preserve SSH, serial login, cooling and storage. Require explicit approval and tested off-device recovery before any flash. No boot or service changes are needed to study the engine.

---

## Historical review · 12 December 2026

**Keep Linux and SSH. Optimize the CUDA kernels and the work done per verified token.** The [3090 developer’s 44% comparison](https://www.reddit.com/r/LocalLLaMA/comments/1ybh30x/i_deleted_linux_nvidiako_cuda_c_and_libc_and/) used a Linux executable. The separate [bare-metal Qwen4 demo](https://github.com/alesha-pro/llm.asm) targets an x86-64 host and a discrete SM86 card. Our Arm64 board has an integrated SM87 GPU and an [NVIDIA firmware boot chain](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/AR/BootArchitecture/JetsonOrinSeriesBootFlow.html). Replacing Linux would also remove our working GPU driver, filesystem, network and SSH services. Restoring those capabilities would be a separate operating-system project.

### Where the time goes

[Six new-code prompts](results/2026-12-12/coding-02/summary.tsv) reached a median 35.01 generated tokens/s and 31.22 including prompt time. Four finished normally. The 55 tokens/s file edits used prompt reuse. Reaching 40 or 50 on new code requires cutting time per generated token by 12.5% or 30.0%.

In the [short6 telemetry](results/2026-12-12/coding-02/short6/telemetry), GPU activity averaged 93.5% across 68 one-second samples from 14:15:08 through 14:16:15, including prompt work. Eliminating every inactive interval would improve that interval's throughput by only about 7% if GPU work stayed fixed. This is an illustration. [GPU activity](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/AT/JetsonLinuxDevelopmentTools/TegrastatsUtility.html) includes time waiting on memory. The log lacks memory-controller utilization and cannot isolate Linux overhead.

### What to try remotely

- **Profile one warmed request** with [Nsight Systems](https://docs.nvidia.com/nsight-systems/UserGuide/) if available. Separate draft generation, target verification, sampling and synchronization. Check memory traffic before tuning arithmetic. Compare unprofiled runs with identical prompts, output quality, wall time and accepted tokens per step.
- **Keep changes per process.** A private SM87 library can fuse operations or change weight decoding under Linux. First investigate IQ2_XXS, used by 72 of 120 main routed expert matrices in our IQ1_M file. The [IQ1_M kernel](dot-experiment/README.md) covered only 16 and measured 32.98 versus 33.02 tokens/s on four prompts. Use the [original backend and rollback procedure](CODING_RUNBOOK.md#profile-and-recovery).
- **Preserve access.** The [display manager was already inactive](HARDWARE.md). Removing startup services primarily changes boot time and idle memory. Keep networking, SSH, storage, GPU and cooling services intact. Leave RAM for the OS and a second SSH session. A driver hang can still require physical intervention.

### Changes that need an on-site fallback

[NVIDIA’s power tables](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html) give MAXN and MAXN_SUPER GPU ceilings of 918 and 1,173 MHz with essentially unchanged memory clocks. Even perfect GPU-clock scaling alone gives 44.74 tokens/s from 35.01. About 57% of token time must scale perfectly to reach 40. Super requires a compatible flash configuration, power supply and cooling. A [minimal Linux image](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/RootFileSystem.html) supports SSH and UART but needs a provisioned login. Neither change is justified by these timings alone.

1. **Before touching boot settings**, verify off-device backups of the NVMe and research data, preserve the matching QSPI recovery configuration and test a spare boot drive. An [APP clone](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/FlashingSupport.html#backing-up-and-restoring-a-jetson-device) omits other partitions. A spare SSD alone cannot undo QSPI changes.
2. **If SSH fails**, check power, Ethernet and the DHCP lease. Use a local console or the [reference carrier’s 3.3 V debug UART](https://developer.nvidia.com/downloads/assets/embedded/secure/jetson/orin_nano/docs/jetson_orin_nano_devkit_carrier_board_specification_sp.pdf#page=28) to inspect boot logs and repair networking or SSH before considering a reflash.
3. **If boot fails**, arrange physical access, a separate Ubuntu 20.04 or 22.04 Linux host, a USB-C data cable and the matching NVIDIA board support package. Confirm P3768 carrier markings before using J14 REC/GND pins 9–10 at power-on. [NVIDIA’s R36.5 recovery guide](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/IN/QuickStart.html) identifies the 16 GB NX as `0955:7323` in host `lsusb`. Recovery mode provides USB access. Flashing can overwrite QSPI and NVMe. Preserve the original drive before writing anything.
