# Round 85 · Private headless pilot

16 December 2026 · Orin NX 16 GB · Jetson Linux R36.5.0 · CUDA 12.6 · boost72 · [Artifact hashes, guard samples and results](../results/2026-12-16/lab-85/pilot.json)

**After the pilot.** See [reference startup](AUTOSTART.md) for the user units, serial access, supervised reboot and terminal client. The results below describe the original manual session.

**Use over SSH.** The installed Python software lives under `~/.local/share/ga1a-os/current` on the reference Jetson. To retrieve the connection details, run this from a private terminal with the existing SSH alias.

```sh
ssh -t jetson 'cd ~/.local/share/ga1a-os/current && python3 -EsB -m ga1a_os.headless access'
```

Run the forwarding command it displays on your own computer, then open the private link. Never paste the key or link into chat, logs or Git. Read the [session guide](HEADLESS.md) for API, detach and restart. The attached gateway runs in user space for this session. It will need a fresh launch after a reboot or model shutdown. The separate migrated model is dormant. Never load two copies at once.

## What was tested

- **Installer.** [One Python archive](PACKAGE.md) built on the Mac, also embedded in the [NVIDIA root filesystem overlay](IMAGE.md). Verified both archives after transfer, extracted into a private folder on the running Jetson, checked hashes and the target prerequisites, and compared the two copies byte for byte. On a disposable path installed 1.4.0, switched to a version-labelled 1.4.1 test build of the same code, verified, rolled back, reverified and uninstalled both versions. Installed 1.4.0 for the owner in a new location. Worker and LAN entry points imported. The optional user unit passed systemd syntax verification. No service was enabled or changed.
- **Engine.** Exported and reverified a [private CUDA recipe](REBUILD.md) with six pinned source files and a record of 151 supporting objects. The [guarded rehearsal](rehearse) copied the 25 pinned files to a separate owner directory and reconstructed the expected library links. About 23 GiB are retained under `~/ga1a-engine/runtime`. It skips existing logs and credentials. Each launch checks hash integrity including the models. An explicit loader search path prevents the compiled absolute build path taking priority. The executable and eight libraries mapped from the copy on the reference Jetson.
- **Isolated model.** With ordinary chat idle and temporarily stopped, the [standalone run](rehearse.py) used port 18094. Including the model hash pass, it took 51.573 s to expose the gateway. This excludes OS boot. Unauthenticated browser API and editor requests were denied. An authenticated synthetic completion returned the requested word with a nonzero model token count in 5.692 s. The engine exited, private session material was removed, the original profile and SSH were rechecked, and loopback chat on port 8094 was healthy.
- **Attached session.** The installed gateway also answered correctly using the existing model in 5.718 s. Both tests charged 113 model output tokens across the editor workflow. The visible answer was one word. This is a connectivity test, separate from raw generation rates. A temporary SSH forward from the Mac returned HTTP 200 for the browser and HTTP 401 without an editor API key. Both listeners bound only to loopback. The test tunnel was closed. The lowest measured available memory in this pilot was 2,230 MiB and peak temperature was 47 °C.
- **Modules.** The installed [manager](MODULES.md) ran 15 CLI calls on a disposable file with four expected refusals and one verified output. Offline tests cover memory, temperature, disk, slot denial, revocation, cancellation, repeat execution, missing software and interruption. No claim of concurrent resource isolation. Linux applications stay under the owner's control.
- **Still open.** The same board provided the OS, drivers and storage throughout. An independent stock build, clean installation, offline engine provision on another device, a bootable minimal image, unattended startup, serial recovery and cold boot comparisons all require further qualification. No public redistribution, flashing, boot changes, new LAN listener or power change took place.

## Rehearsal conditions

Use only a spare or approved idle qualified reference system with no existing GA1A installation, a fresh destination and enough room for the duplicate engine. First follow [the device procedure](../AGENTS.md#run-jetson-experiments-safely), package verification and installation. Place the trusted zipapp as ga1a.pyz alongside rehearse and rehearse.py in a fresh owner-only directory with a lowercase alphanumeric name under the home directory. Generate runtime.sha256 over the checked-out jetson copies of serve, qwen4, tune/monitor.py, boost72.sha256 and profile.boost72 relative to that folder. Pin the bundle files including runtime.sha256 with inputs.sha256 before transfer. From the runtime root use the absolute wrapper path with nohup, separate logs and closed standard input. Check the one-second guard, all exits, loaded paths, original profile, SSH and health. Keep the private raw logs outside Git.
