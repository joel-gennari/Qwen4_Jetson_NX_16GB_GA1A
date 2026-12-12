# How far to take Qwen4 on the Orin NX

2026-12-12 · Jetson Orin NX 16 GB · Linux R36.5 · MAXN

**Keep Linux and SSH. Optimize the CUDA kernels and the work done per verified token.** The [3090 developer’s 44% comparison](https://www.reddit.com/r/LocalLLaMA/comments/1ybh30x/i_deleted_linux_nvidiako_cuda_c_and_libc_and/) used a Linux executable. The separate [bare-metal Qwen4 demo](https://github.com/alesha-pro/llm.asm) targets an x86-64 host and a discrete SM86 card. Our Arm64 board has an integrated SM87 GPU and an [NVIDIA firmware boot chain](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/AR/BootArchitecture/JetsonOrinSeriesBootFlow.html). Replacing Linux would also remove our working GPU driver, filesystem, network and SSH services. Restoring those capabilities would be a separate operating-system project.

## Where the time goes

[Six new-code prompts](results/2026-12-12/coding-02/summary.tsv) reached a median 35.01 generated tokens/s and 31.22 including prompt time. Four finished normally. The 55 tokens/s file edits used prompt reuse. Reaching 40 or 50 on new code requires cutting time per generated token by 12.5% or 30.0%.

In the [short6 telemetry](results/2026-12-12/coding-02/short6/telemetry), GPU activity averaged 93.5% across 68 one-second samples from 14:15:08 through 14:16:15, including prompt work. Eliminating every inactive interval would improve that interval's throughput by only about 7% if GPU work stayed fixed. This is an illustration. [GPU activity](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/AT/JetsonLinuxDevelopmentTools/TegrastatsUtility.html) includes time waiting on memory. The log lacks memory-controller utilization and cannot isolate Linux overhead.

## What to try remotely

- **Profile one warmed request** with [Nsight Systems](https://docs.nvidia.com/nsight-systems/UserGuide/) if available. Separate draft generation, target verification, sampling and synchronization. Check memory traffic before tuning arithmetic. Compare unprofiled runs with identical prompts, output quality, wall time and accepted tokens per step.
- **Keep changes per process.** A private SM87 library can fuse operations or change weight decoding under Linux. First investigate IQ2_XXS, used by 72 of 120 main routed expert matrices in our IQ1_M file. The [IQ1_M kernel](dot-experiment/README.md) covered only 16 and measured 32.98 versus 33.02 tokens/s on four prompts. Use the [original backend and rollback procedure](CODING_RUNBOOK.md#profile-and-recovery).
- **Preserve access.** The [display manager was already inactive](HARDWARE.md). Removing startup services primarily changes boot time and idle memory. Keep networking, SSH, storage, GPU and cooling services intact. Leave RAM for the OS and a second SSH session. A driver hang can still require physical intervention.

## Changes that need an on-site fallback

[NVIDIA’s power tables](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html) give MAXN and MAXN_SUPER GPU ceilings of 918 and 1,173 MHz with essentially unchanged memory clocks. Even perfect GPU-clock scaling alone gives 44.74 tokens/s from 35.01. About 57% of token time must scale perfectly to reach 40. Super requires a compatible flash configuration, power supply and cooling. A [minimal Linux image](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/RootFileSystem.html) supports SSH and UART but needs a provisioned login. Neither change is justified by these timings alone.

1. **Before touching boot settings**, verify off-device backups of the NVMe and research data, preserve the matching QSPI recovery configuration and test a spare boot drive. An [APP clone](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/FlashingSupport.html#backing-up-and-restoring-a-jetson-device) omits other partitions. A spare SSD alone cannot undo QSPI changes.
2. **If SSH fails**, check power, Ethernet and the DHCP lease. Use a local console or the [reference carrier’s 3.3 V debug UART](https://developer.nvidia.com/downloads/assets/embedded/secure/jetson/orin_nano/docs/jetson_orin_nano_devkit_carrier_board_specification_sp.pdf#page=28) to inspect boot logs and repair networking or SSH before considering a reflash.
3. **If boot fails**, arrange physical access, a separate Ubuntu 20.04 or 22.04 Linux host, a USB-C data cable and the matching NVIDIA board support package. Confirm P3768 carrier markings before using J14 REC/GND pins 9–10 at power-on. [NVIDIA’s R36.5 recovery guide](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/IN/QuickStart.html) identifies the 16 GB NX as `0955:7323` in host `lsusb`. Recovery mode provides USB access. Flashing can overwrite QSPI and NVMe. Preserve the original drive before writing anything.
