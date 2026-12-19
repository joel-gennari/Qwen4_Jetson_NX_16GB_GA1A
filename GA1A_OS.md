# GA1A OS

19 December 2026 · Reference installation and qualification · [Active checklist](ROADMAP.md#ga1a-os)

**Running on the reference board** · [Resident ISTA Qwen4 64K](ga1a_os/ISTA_RESIDENT.md) is the default model for the workstation and its private text gateway. The Jetson loads it once and keeps it ready across terminal sessions. The previous 32K owner’s [six launches](results/2026-12-19/lab-141/README.md) took a median 0.61 seconds to reach the prompt. The [coding comparison](README.md#coding-performance) shows where ISTA improved first-pass repairs and where original Qwen4 generated faster.

**Original Qwen4** · Use `ga1a --qwen4` for the signed [1.13.0 gateway](ga1a_os/UPDATES.md), boost72, [browser document editing](chat/README.md#edit-one-document) and editor tools. The resident add-on is installed separately. Clean installation and recovery on a separate minimal Linux system remain open.

**Coding without an editor** · Use the [current workstation launcher](ga1a_os/PROJECT.md) to run `ga1a` for conversation and reviewed local file edits and `ga1a ask` for a single question. The installed [worker](ga1a_worker/README.md) accepts a separate, reviewed plan for a dedicated working copy. It can resume across restarts, request approval for each diff and check dependencies. A single conversational workflow for selecting files, reviewing a plan and managing the job remains to be built. Cline is optional.

**Goal** · Give one owner a headless Linux computer that runs GA1A locally and still accepts their own software. Start with the Orin NX 16 GB. Build one GA1A package for two routes.

- **GA1A OS** puts the package on [NVIDIA minimal Jetson Linux](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/RootFileSystem.html) with the matching board support, CUDA, cooling, storage, SSH and serial console. A desktop is optional.
- **GA1A Installer** adds that same package to a supported JetPack system. Preserve the owner's apps, data, network and boot configuration. An incompatible host gets an explanation before any change.

The intended first run is power on, connect to a trusted LAN, pair the owner and open a private browser link or connect an editor. Keep inference on loopback and use the [authenticated gateway](chat/LAN.md) for optional LAN access. No Mac dependency. Aim for one download with a clear preview of additional model downloads, storage needs and permissions.

**What exists today** · A [working headless pilot](ga1a_os/PILOT.md) on the existing Jetson, [owner installer](ga1a_os/PACKAGE.md), [loopback gateway](ga1a_os/HEADLESS.md), [headless worker](ga1a_worker/README.md), [one approved file operation](ga1a_os/MODULES.md) and [live performance measurements](ga1a_os/PROFILE.md). The [minimal Linux overlay](ga1a_os/IMAGE.md) still requires a separately provisioned NVIDIA system. A supervised reboot passed on the existing JetPack installation. Separate image boot and recovery remain unqualified. Leave app catalogues, custom desktop environments, automatic app discovery and a bare-metal port out of scope.

## Five components

| Component | Owns | Keep separate |
| --- | --- | --- |
| Core | Original request, project context, plans, approved memory, checks and restart recovery | No unrestricted shell or implicit permission from a previous conversation |
| Engine | Model loading, tokenizer, drafting, GPU kernels, context limit and inference API | Pin weights and model settings separately from board libraries and firmware |
| Tools | Small, named operations with typed inputs, scoped access and checkable outputs | Installing Linux software grants GA1A no access |
| Manager | Installed modules, permissions, resource decisions, status, cancellation and rollback | One local interface first. Keep it usable when the model is unloaded |
| OS | Minimal Linux, device support, headless startup, networking and recovery | Retain the standard Linux package manager and the owner's administrative access |

Keep the API, Core, Manager and module interface stable across upgrades. Change one hardware or model manifest at a time. Repeat [portability checks](portability/README.md#requalification-checklist) and [matched workflow tests](portability/HARNESSES.md) against each new model's own direct answers. Never assume a library or draft model transfers to another chip or checkpoint.

## 1. Account for a pass

**Measured on 16 December.** The [Round 83 trace](ga1a_os/PROFILE.md) puts 64.764 of 77.134 traced ms into verification, including 11.305 ms for grouped15. The unprofiled control took 73.579 ms/pass. Gaps totalled 5.253 traced ms and their causes remain unresolved. Hardware memory counters were unavailable. Keep boost72 as the reference.

**To repeat**, first reproduce the saved budget locally. Then follow [device preflight](AGENTS.md#run-jetson-experiments-safely). Check SSH, other jobs, profile, loaded libraries, model hashes, disk, temperature and memory. Preserve the initial running state. If the slot is busy, leave it alone. The isolated runner temporarily stops idle chat and restores it. Leave system configuration, boot and power unchanged.

From the source root, these commands use only recorded evidence and a fresh temporary directory.

```sh
python3 -B -m unittest discover -s ga1a_os
python3 -B -m ga1a_os.baseline
work=$(mktemp -d)
python3 -B -m ga1a_os.stage "$work/ga1a-preflight.tar"
tar -tf "$work/ga1a-preflight.tar"
```

**Control** · [Round 73](jetson/stock73/README.md) used IQ1_M, Q8 DFlash2 with four proposals, boost72, 32K, MAXN, greedy decoding, thinking off and six uncached short prompts with long code replies. The [offline report](ga1a_os/baseline.py) matches the six answer hashes and counts to the [Round 72](jetson/speed71/README.md) acceptance records. It derives **73.376 ms per pass**, **3.857 outputs per pass** including initial tokens and **71.33% draft acceptance**. This is 52.57 generation tokens/s or 49.28 including request time. Median first text was 1.262 s. Model load, LAN and editor time were outside these measurements.

**Hypothesis** · Improving target verification or the accepted draft prefix will save more time than stripping Linux services. Use an isolated, warmed four-proposal trace and matching unprofiled control. Measure the following in order. Attribute overlapping work only once. Keep unknown time visible. End with a ranked cost, the cost of tracing itself and one proposed change. If counters are unavailable, document the gap and keep the control.

| Part of the path | Evidence and physical limits | Measure on boost72 |
| --- | --- | --- |
| Input and prompt processing | Six JSON bodies total 3,631 bytes. At 1 Gbit/s the payload alone takes 0.029 ms. The local server spent 7.149 s processing 711 input tokens. | Separate network, tokenisation, first text and generation. Compare fresh 20K and 28K prompts with cached follow-ups separately. |
| Memory and storage | At 102.4 GB/s peak, 794 MB of routed expert weights would take 7.76 ms with 24 distinct experts fetched once per layer. This excludes other traffic and compute. | Measure actual DRAM reads and writes, cache reuse, mapped table faults and contention. Count simultaneous compute and transfer once. |
| Target verification | About 10.07 billion arithmetic operations per pass in routed projections alone. An older trace attributed 84.44% of elapsed time to target verification. | Time each projection format, attention, state updates and repeated conversions. Check whether throughput is limited by compute or memory. |
| Draft and sampling | 4,177 of 5,856 proposals accepted. At today's pass cost four perfect proposals yield about 68.14 tokens/s in steady state. | Count accepted prefixes by position, draft and sampling time, edits and new code separately. |
| Host and OS | An [older trace](jetson/round11/README.md) found 5.99% total gaps and 0.104% between graph launches. These overlap. Neither measures Linux overhead. | Time host preparation and uncovered waits. Measure boot, idle RAM and loaded headroom separately from generation. |

[Full calculations](BARE_METAL.md) · [Interactive calculator](performance.html). At unchanged yield, 60 tokens/s needs 64.29 ms per pass. At 80% acceptance and 4 ms net saved, the model predicts 60.60 tokens/s. Even perfect four-token drafting needs 50 ms per pass for 100 sustained tokens/s. These are scenarios. The actual hardware ceiling is unknown.

## 2. Test one improvement

**Recheck · 17 December.** [Round 94](jetson/speed94/README.md) repeated the speed gain but failed two strict caller checks on both builds. Keep boost72. For local changes the updated [Project Chat](chat/README.md#edit-one-document) lets the user choose a passage. All three bounded edits were quicker with identical whole-file results.

**Decision · 16 December.** [Round 84](jetson/speed84/PLAN.md) improved all six long generation times with matching replies. 53.24 tokens/s is an isolated result. The caller acceptance gate failed in both arms. Keep boost72 selected.

The initial plan started with the [grouped15 probe](ga1a_os/PROFILE.md#what-could-move-5257-tokenss). Compare four output rows per warp with the qualified two. A 10% shorter kernel would save about 1.08 ms per ordinary pass if the trace shares hold. Test it in isolation first. Keep the working library untouched.

Use the [profiling backlog](ROADMAP.md#reversible-profiling-and-implementation) to pick one measured cost. Declare the expected saving, control, threshold and rollback before testing. Alternate at least three matched pairs with identical prompts, sampling, limits and cache conditions. Keep profiled runs outside speed claims. Compare pooled generation and wall throughput, first text, temperature, RAM, edit quality and verified fixes per hour.

Follow [the paired checks](jetson/speed71/PLAN.md) with boost72 as the control. Require bitwise parity and identical replies for a transparent kernel change. For altered draft behaviour, verify the target decisions and score fresh independent tasks. Never execute timing answers. Preserve a direct control, check the two known short cutoffs and validate unseen multi-file work separately. Record a rejection as a result. Restore the starting profile and service, then verify SSH and health. Move on after one decision. **Aim for 60 tokens/s while keeping release readiness independent of that target.**

## 3. Prepare one package

The [offline builder](ga1a_os/stage.py) prepares a private **preflight archive**. It checks the saved boost72 qualification, stages the two launchers and both profiles, and writes the timing reference and checksums. The [checkout default](jetson/profile) stays on boost. Only the staged copy selects [boost72](jetson/profile.boost72). The archive contains no weights, compiled runtime, user data or service installer.

On a trusted, idle test system, compare the extracted `controls.sha256` from the kit directory and `required.sha256` from the root of a separate candidate runtime using `sha256sum -c`. The second list covers the recorded stock binaries, both tuned profiles, shared template and three model files. Hashing weights can disturb caches. Do it outside timings. A match checks file contents only. Verify library links, actual loaded paths, host dependencies and behaviour independently. Keep the archive away from the serving directory.

**Private package · 16 December.** The [zipapp](ga1a_os/PACKAGE.md) installs the Python software and reference controls. [Runtime migration](ga1a_os/HEADLESS.md#separate-runtime-for-a-provisioned-system) verifies and copies exactly the listed files from an existing qualified engine. The [build recipe](ga1a_os/REBUILD.md) preserves the final CUDA patches and inventories the original link inputs. No software or weights are fetched automatically.

A new host without an existing qualified runtime still needs to reproduce the [build chain](SETUP.md#rebuilding-on-another-jetson) through [down72](jetson/speed71/README.md). Package the shared worker and gateway alongside the verified engine. Check board, JetPack, free space and [third-party terms](THIRD_PARTY.md) before fetching missing components. Install in a fresh versioned location. Verify locally before switching. An interrupted, incompatible or corrupt installation must leave the previous version usable. Keep model data, user files and credentials outside updates.

## 4. Let the owner extend it

The [module manager](ga1a_os/MODULES.md) implements a single versioned gzip adapter for a small file. It verifies an exact decompression round trip before publishing. The owner approves every input and new destination. It measures resources at dispatch and before publishing. It cannot reserve resources against external clients. No camera, graphics suite or store is required for the base install.

- **Add a module.** The owner can install compatible software normally. Their assistant may prepare a reviewable recipe. A versioned description names the operation, supported versions, inputs, output check, memory estimate and required file or device access. Bind it to a reviewed adapter. Treat model responses and module descriptions as data. Keep installation, permission and execution separate.
- **Control access.** Default to disabled. Allow one approved operation on specific inputs and destinations. Recheck scope on dispatch, stop on changed permissions and let the owner revoke access. Avoid a general command runner. Keep [automatic tool selection](quality/loading78/README.md) experimental. Remove a module without deleting the owner's application or files.
- **Manage resources.** Start with one job at a time. Check the active slot, available shared RAM, temperature, disk and expected peak demand. Queue or decline work when busy, unknown or too large. Keep foreground access and SSH responsive. Show the reason. Defer automatic unloading until explicit save, idle release, reload cost and recovery have been tested. Never interrupt another job.
- **Prove it.** Test denial, unavailable software, low memory, cancellation, failed output checks and restart without duplicate actions. The [Round 73 low point](results/2026-12-16/lab-73/guards.json) was 2,131 MiB available. The [Round 83 long-input check](results/2026-12-16/lab-83/guards.json) reached 1,685 MiB. Neither value guarantees space for another application. The [experiment guard](jetson/tune/monitor.py) stops isolated trials at or above 75 °C or below 1,200 MiB available. Establish a separate operating reserve from measurements before admitting concurrent work.

## 5. Qualify the image

[Reference startup](ga1a_os/AUTOSTART.md) passed a supervised restart on the existing installation. The owner signed in via USB serial. Wired SSH returned and the authenticated gateway was ready 67 seconds after Linux started.

**Resume here.** Follow the [image assembly and recovery prerequisites](ga1a_os/IMAGE.md). Use the same package on a clean compatible JetPack installation and on a separate minimal Linux test image. Provide a provisioned owner login and independently tested serial access. Verify boot without a monitor, authenticated access after a restart, the sample module, safe handling of resource pressure, upgrade, uninstall and rollback. Compare cold boot to ready, loaded RAM, sustained generation, first text and verified work. Preserve user-installed software across GA1A updates.

[Explicit approval](ROADMAP.md#discussion-required) precedes live service, boot, storage, firmware or power changes. Before flashing, verify off-device NVMe and QSPI backups, an independent USB recovery host and a tested restore. The [same-drive snapshot](snapshots/2026-12-12-boost/README.md) cannot recover the entire board. Keep Super separate. Follow the [release checklist](PRIVACY.md#before-sharing) before distribution.
