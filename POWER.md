# Orin NX power and recovery · 2026-12-12

**A one-click change is plausible between compatible modes on the same image.** The installed Orin NX already runs MAXN. Super requires a different flash configuration. A Super image would provide 25 W, 40 W and MAXN_SUPER, with no separate standard MAXN entry. Plan one local maintenance session to change images. Never flash from a chat request.

## Check the board

Click **Power status** in Project Chat or run `./Qwen4.command --power-status` from the Mac. The [reader](chat/power.py) uses the existing SSH alias and checks the active power table, GPU mask and clock limits without starting the model. On the Jetson itself, run `python3 -B chat/power.py` in the source checkout. These controls are read-only. The standalone llama.cpp UI does not include this panel. Use **Refresh** during generation for a new temperature sample. Fan-controller status describes the service only. It cannot certify airflow or cooling capacity. The Qwen4 `--boost` option selects inference libraries and context size.

## Can one request run at higher power?

Read-only recheck on 12 December with the 32K boost server sleeping. The active table, live GPU mask and frequency list agree with standard MAXN. Both GPU frequency limits read 918 MHz even while chat slept. That suggests checking for pinned clocks. The readings alone cannot tell us whether someone ran `jetson_clocks`.

| Image and mode | GPU ceiling | CPU ceiling | GPU mask in supplied table |
| --- | ---: | ---: | ---: |
| Standard or Super, 25 W | 408 MHz | 1,497.6 MHz | 240 |
| Standard MAXN, current | 918 MHz | 1,984 MHz | 240 |
| Super 40 W | 1,173 MHz | 1,497.6 MHz | 240 |
| MAXN_SUPER | 1,173 MHz | 1,984 MHz | 240 |

The Super rows use the **inactive** configuration shipped with this OS and [NVIDIA’s Orin NX 16 GB tables](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html#supported-modes-and-power-efficiency). Confirm the actual table after flashing. Mode 0 means different things on the two images.

- **Today**, 25 W → MAXN could provide an economy setting and restore today's speed on demand. It would lower everyday GPU performance substantially. There's no higher step from the current MAXN.
- **After a Super flash**, try 25 W → 40 W first if an economy mode is useful. For maximum everyday GPU speed, test leaving 40 W selected with normal dynamic clock scaling. Moving from 40 W to MAXN_SUPER raises the CPU ceiling but offers no higher GPU ceiling. Measure the benefit before adding that transition.
- **Reboot constraints.** The mask determines which GPU processing clusters are enabled. Changing it after GPU initialization requires a reboot. The 10 W and 15 W entries use mask 252 here, so exclude them from per-request changes to mask 240. NVIDIA also [requires a reboot to change modes after running jetson_clocks](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html#maximizing-jetson-orin-performance). A matching mask removes one blocker. It does not establish live switching support.

### Keeping today's 918 MHz ceiling as the regular setting

Standard MAXN and MAXN_SUPER belong to different images. The 25 W option on a Super image would lower the GPU ceiling to 408 MHz. If the goal is to preserve today's GPU limit for regular use, investigate a different approach during local maintenance.

Keep one qualified 40 W profile, allow normal load-based scaling and test a lower GPU maximum for regular use. Only if the flashed NX exposes both steps and supports changing the limit live, temporarily raise the ceiling from 918 to 1,173 MHz for a single generation. Restore the lower ceiling afterwards. This would avoid repeatedly changing the board power mode. It would still be a 40 W profile with a different CPU limit from today's MAXN. [NVIDIA documents GPU frequency control](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/Clocks.html#configuring-gpu-clocks) with AGX Orin examples. The NX behavior and available steps after flashing are **unverified**. A GPU limit alone cannot bound whole-board power or temperature.

### What an automatic switch would require

1. With local recovery available, test both directions under supervision, first idle and then with the model resident. Use the supported power manager. Abort on a reboot prompt or any unexpected mode, GPU mask, CPU availability or clock limit. Never accept a reboot automatically. Verify the previous configuration after each round trip.
2. Power changes affect the **entire board** and persist across restarts. A Jetson-side controller would need exclusive ownership of the inference slot across browser, terminal and direct API traffic. Refuse to switch during other work. A browser lock alone cannot prevent a second client from borrowing the high-power window.
3. Use the [planned Lightning toggle](ROADMAP.md#lightning-mode--to-test-later) for **one generation**. The first click requests the verified higher setting. A second click cancels the request or immediately restores regular speed during generation. Confirm the actual state on the board and provide equivalent terminal controls. Keep the browser and chat server unprivileged. Accept no shell commands, paths or mode numbers from requests. Capture and verify the starting state, enforce a short deadline and verify the higher mode before inference. Preview, indexing and queued work should never trigger a switch.
4. Restore and verify the original mode after completion, cancellation, timeout or disconnect. An independent watchdog and startup recovery must handle controller failure or power loss. Block further switches on a failed restore. Test these failure paths before enabling the controls. Preserve all thermal and current protections.

**Cooling must work even if the user walks away.** Require a working thermal monitor on the Jetson, a hard time limit and a local stop control independent of chat. On missing telemetry, excessive temperature or a failed restore, stop the workload on the board and block further requests until the baseline is verified. Closing a browser or killing a benchmark client is insufficient. The existing [guard](jetson/tune/monitor.py) stops its child at 75 °C or below 1,200 MiB available. On live trials it guards only the client. [NVIDIA's thermal protections](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html#thermal-management) include throttling and emergency shutdown. These are last resorts. Keep the current image if the hardware or recovery path cannot be verified.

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

Using the [current sustained result](results/2026-12-12/lab-07/summary.tsv), perfect scaling would give 45.03 × 1,173 / 918 = **57.54 tokens/s**. To reach 50, about 46% of generation time would have to scale ideally with GPU frequency while everything else stayed constant. Memory bandwidth, a different CPU limit, power throttling and switching overhead could erase much of the gain. No Super run has been measured here.

## Upgrade decision

1. **Confirm the hardware in person.** Verify the carrier variant, adapter rating under combined module and peripheral loads, and a thermal solution rated for 40 W. The observed input voltage exceeds [NVIDIA’s 8 V minimum for Orin NX Super](https://forums.developer.nvidia.com/t/engineering-confirmation-for-modular-12v-5a-power-rail-design-orin-xavier-nano/356943/5). A voltage sample cannot establish current capacity, transient stability or cooler performance.
2. **Prepare independent recovery.** Have a compatible Ubuntu host, working USB data cable, access to Force Recovery and a local console. Verify external backups of NVMe data and boot firmware, including custom boot entries, overlays and network settings. A spare test SSD helps preserve the original root filesystem. The module’s QSPI firmware is shared across disks, so an SSD swap alone cannot guarantee rollback. [NVIDIA backup and restore guidance](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/FlashingSupport.html).
3. **Use the supported board configuration during planned downtime.** [NVIDIA’s R36.5 Quick Start](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/IN/QuickStart.html) lists `jetson-orin-nano-devkit-super` for this module on the reference carrier. The documented initrd flash covers QSPI and external storage. Check vendor guidance first if the physical carrier differs. Boot, NVMe detection, network setup or SSH failure can all prevent remote reconnection.
4. **Test 40 W first.** Verify boot and SSH locally, confirm the new GPU frequency list and compare the same weights, prompts, draft settings and context. Record wall time, decode, answer quality, temperatures, throttling and power through sustained load. Consider MAXN_SUPER only as a further measured experiment. NVIDIA documents a separate `-super-maxn` flash configuration for extended MAXN testing.
