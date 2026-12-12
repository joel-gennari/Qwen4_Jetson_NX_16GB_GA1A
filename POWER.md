# Orin NX power and recovery · 2026-12-12

**The Jetson is at the highest GPU frequency its current installation exposes. Super could raise that ceiling from 918 to 1,173 MHz (+27.8%).** It requires a different flash configuration. I would keep this installation running until a local recovery session is practical.

## Device evidence

Read-only inspection via `ssh jetson` at approximately 14:25–14:27 UTC+11. No privileged access, new inference, configuration change, flash or reboot.

| Check | Result |
| --- | --- |
| JetPack / L4T | 6.2.2+b24 / R36.5.0, AArch64, kernel 5.15.185-tegra |
| Module and carrier | Chosen ID 3767-0000-303 (Orin NX 16 GB). Device tree compatible with P3768-0000 + P3767-0000. Carrier revision and physical board unverified. |
| Boot | `TNSPEC` and `COMPATIBLE_SPEC` identify `jetson-orin-nano-devkit`. NVMe root at `/dev/nvme0n1p1`. JetsonIO default boot entry with camera overlay entries present. |
| Active modes | `nvpmodel -q --verbose` reports MAXN, ID 0. `/etc/nvpmodel.conf` links to `nvpmodel_p3767_0000.conf`. Other modes are 10 W, 15 W and 25 W. |
| GPU | `/sys/class/devfreq/17000000.gpu/` reports min, max and sampled current frequency of 918 MHz. Available steps are 306, 408, 510, 612, 714, 816 and 918 MHz. |
| CPU and memory | All eight cores online, performance governor, 1,984 MHz ceiling. EMC cap 3,199 MHz. |
| Supply and cooling | INA3221 VDD_IN read 19.352 V once. Fan controller active. All three reported overcurrent event counters read zero at inspection. |

A separate `nvpmodel_p3767_0000_super.conf` ships with the OS. Its mode 0 is MAXN_SUPER and its default mode 4 is 40 W. Neither changing the symlink nor requesting mode 0 again adds a GPU frequency step. The currently selected mode already permits all four GPU processing clusters. There is no supported faster runtime setting in the active table.

## What would Super buy?

[NVIDIA’s R36.5 Orin NX 16 GB power tables](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html#supported-modes-and-power-efficiency) give both Super 40 W and MAXN_SUPER the same 1,173 MHz GPU limit. The 40 W profile limits the CPU to 1,497.6 MHz, while MAXN_SUPER retains 1,984 MHz. Memory speed is essentially unchanged. NVIDIA treats MAXN modes as experimental and warns that throttling can limit sustained performance.

On the [35.01 tokens/s new-code run](results/2026-12-12/coding-02/short6/telemetry), 48 of 89 one-second samples showed at least 95% GPU activity, peak GPU temperature was 51.3 °C and peak sampled module input was 19.26 W. These short samples include model loading and cannot certify sustained 40 W cooling or distinguish computation from memory stalls.

If only GPU clock changes and every millisecond scales perfectly, 35.01 × 1,173 / 918 gives **44.74 tokens/s**. To reach 40, roughly 57% of the original time must scale ideally with that clock. Reaching 50 would require additional gains. These are sensitivity calculations, not Super benchmarks. The [six-task results](results/2026-12-12/coding-02/summary.tsv) are the baseline for a controlled retest.

## Upgrade decision

1. **Confirm the hardware in person.** Verify the carrier variant, adapter rating under combined module and peripheral loads, and a thermal solution rated for 40 W. The observed input voltage exceeds [NVIDIA’s 8 V minimum for Orin NX Super](https://forums.developer.nvidia.com/t/engineering-confirmation-for-modular-12v-5a-power-rail-design-orin-xavier-nano/356943/5). A voltage sample cannot establish current capacity, transient stability or cooler performance.
2. **Prepare independent recovery.** Have a compatible Ubuntu host, working USB data cable, access to Force Recovery and a local console. Verify external backups of NVMe data and boot firmware, including custom boot entries, overlays and network settings. A spare test SSD helps preserve the original root filesystem. The module’s QSPI firmware is shared across disks, so an SSD swap alone cannot guarantee rollback. [NVIDIA backup and restore guidance](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/FlashingSupport.html).
3. **Use the supported board configuration during planned downtime.** [NVIDIA’s R36.5 Quick Start](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/IN/QuickStart.html) lists `jetson-orin-nano-devkit-super` for this module on the reference carrier. The documented initrd flash covers QSPI and external storage. Check vendor guidance first if the physical carrier differs. Boot, NVMe detection, network setup or SSH failure can all prevent remote reconnection.
4. **Test 40 W first.** Verify boot and SSH locally, confirm the new GPU frequency list and compare the same weights, prompts, draft settings and context. Record wall time, decode, answer quality, temperatures, throttling and power through sustained load. Consider MAXN_SUPER only as a further measured experiment. NVIDIA documents a separate `-super-maxn` flash configuration for extended MAXN testing.
