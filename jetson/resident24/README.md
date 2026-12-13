# A 32K session with per-reply drafting

This is an opt-in alternative to the [4K lab](../../quality/norm23/README.md). One server holds the target and draft models in memory. Normal replies use the usual router. Direct decoding caps proposals at zero for one request and clears the prompt cache for that request. The next ordinary request returns to automatic drafting. Selection affects generation, independently of the reasoning budget. It does not switch layers, alter expert count or run a second copy of the model.

**Service impact.** Start from an idle running boost instance. The launcher holds the experiment lock and suspends ordinary port 8094 for the entire session. The private model listens only on the Jetson’s loopback port 18094. On macOS an SSH tunnel uses the same local port. Keep the terminal open. Control-C closes the helper and restores ordinary boost. Wait for the restoration message before starting another session. Closing a browser tab leaves the helper running. Use one helper at a time.

## Install once

Use the [private router build](../../quality/switch24/README.md) on a qualified board. From the Mac checkout run `bash jetson/resident24/install` to install the tested binary with its wrappers from lab-24-switch. If following the reproduction example, use `bash jetson/resident24/install private-switch`. The script checks the specific binary hash, creates a separate directory and refuses to overwrite an existing installation. A different build needs independent qualification. No changes to the boot configuration, system services, weights, normal router or boost manifest.

### Add adaptive prompt batching

Follow the [Round 29 build and qualification](../../quality/adaptive29/README.md). For an identical verified build on the Jetson, run `bash jetson/resident24/install --adaptive BUILD_DIRECTORY` from the Mac checkout. Replace BUILD_DIRECTORY with the single directory name under the Jetson runtime root. The installer checks the private library digest and creates resident29 separately, even if an original resident24 installation exists. Each installer refuses to overwrite its own directory. The original one-time install is unnecessary for a batching-only installation.

The updated `--resident` launcher selects resident29 when its manifest exists and otherwise uses resident24. Both validate the library and profile before serving. A failed check stops startup. To choose an existing original installation explicitly, run `QWEN4_RESIDENT_VERSION=24 ./Qwen4.command --resident`. Use 29 to require the new version. Keep the switch off to retain the normal prompt schedule. Control-C returns to ordinary boost.

The [guarded check](BATCH.md) covers the chat path and the native API. The private router returns the prompt limit, chunk count and largest chunk. These are separate from draft proposal widths. As with the original session, use only with an idle Jetson and one trusted client.

## Launch

- Plain chat on macOS uses `./Qwen4.command --resident`.
- Project Chat on macOS uses `./Project-Chat.command --resident` with an optional path to a Git checkout.
- On the Jetson, use `python3 -B chat/lan.py "$LAN_IP" --resident` with the [usual HTTPS setup](../../chat/LAN.md). The browser and API share this model. This gateway is appropriate only for a trusted single user.
- For the original 4K Direct implementation, Looping or More experts, stop this session and launch the existing `--lab` option. The resident server cannot perform those architecture changes.

## Checks and rollback

The [host](host.py) validates loaded library paths and the capability marker and holds the server until the control stream closes. The standard one-second guard shuts down the child at 75 °C or below 1,200 MiB available. The runtime keeps operational status and guard records under `runs/resident24.*` or `runs/resident29.*`. The server discards its output logs, and the session does not persist messages. Losing a network connection can delay recovery until SSH detects it. Check the exit record, idle lock, profile and health after any interruption. Never force a restart over an active inference process.

The [smoke check](check.py) uses the same client and guard. It requires an idle boost instance and temporarily interrupts ordinary access. Compare three alternating pairs of fixed calculations. Require correct answers, no per-request restoration, a live 32K server and successful final restoration. These checks test the cost of switching, separate from coding quality. Roll back by closing the session and starting the normal launcher.

On 13 December 2026 the [live helper check](../../results/2026-12-13/lab-24/resident.json) answered all six arithmetic questions correctly in one session. Setup took 24.62 s, teardown 24.80 s. Two ordinary requests reused prompt tokens, so use the [uncached controls](../../quality/switch24/README.md) for generation comparisons. Peak temperature was 45.656 °C with at least 2,308 MiB available. The guard exited successfully. The normal service, hashes, process maps, port and lock were checked after restoration.
