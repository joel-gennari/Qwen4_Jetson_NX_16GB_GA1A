# Run Qwen4 on a headless Jetson Orin NX 16 GB

For a Mac or Linux PC running Magnitude use [local terminal chat](ga1a_os/LOCAL.md).

**Model choice.** The reference Jetson keeps [ISTA Qwen4 32K Quick](ga1a_os/ISTA_RESIDENT.md) loaded by default. Use `ga1a doctor` to check the active owner. The base setup below provisions the original Qwen4 service. Installing the [resident add-on](ga1a_os/ISTA_RESIDENT.md#install-on-a-qualified-reference-system) requires the additional ISTA weights and optimised libraries. Only one owner should start at boot.

## Guided setup

From a trusted source checkout run `python3 -IB setup_ga1a.py` as your normal user. Use `--check` first for a read-only check. The [setup script](setup_ga1a.py) detects the machine.

- **Provisioned Jetson**. The fresh path checks board compatibility, owner directories, runtime and weight hashes. After confirmation it runs the source installer below with `--keep-loaded`. A separate choice starts the two user units when idle. It never enables boot startup or changes the network. For the ten-minute idle policy use the manual steps below without `--keep-loaded`.
- **Existing Jetson**. Setup runs local diagnostics only. If a fresh installation was interrupted after the files were installed, check the [manual start steps](#install-the-owner-tools). Use the [signed upgrade guide](ga1a_os/UPDATES.md) to change versions.
- **Other computer**. Setup installs the workstation client, tests its connection and gives the next step. Repeating setup preserves a current launcher. A failed connection leaves the launcher available for `ga1a doctor`. No shell startup file is modified.

The source installer builds locally. It does not flash Linux, install CUDA, fetch weights or build the inference runtime. See [rebuilding on another Jetson](#rebuilding-on-another-jetson) for a new device.

## Connect your computer

Use Python 3.10+ and OpenSSH. If `ssh jetson` already logs you into the correct owner account with a key, run the setup command above. Otherwise, in your personal SSH config (`~/.ssh/config` or `%USERPROFILE%\.ssh\config`), add a host entry with your board's address and Linux owner name.

```text
Host jetson
    HostName YOUR_JETSON_ADDRESS
    User YOUR_JETSON_USER
```

Verify the host key against the Jetson console before accepting it. Arrange public-key login for that account and keep the private key on your computer. Run `ssh -o BatchMode=yes jetson true` to check noninteractive login. The workstation requires a trusted host key and never asks for the board password.

## Install the owner tools

**Requires an already provisioned Jetson.** The installer checks Orin NX 16 GB, L4T R36.5.0, the reference device tree, CUDA 12, Python 3.10+ and the verified boost72 runtime with matching launcher under `~/qwen4`. Obtain weights and build the engine separately. See [rebuilding on another Jetson](#rebuilding-on-another-jetson). A stock Jetson alone does not satisfy these checks. A fresh board has yet to pass end-to-end qualification.

On a fresh owner account with that runtime, from the cloned source directory, run without sudo

```sh
./install-ga1a --keep-loaded
systemctl --user daemon-reload
systemctl --user start ga1a-reference.service
```

Wait for the model and gateway checks to finish. Verify readiness and start the terminal.

```sh
(cd ~/.local/share/ga1a-os/current && python3 -EsB -m ga1a_os.smoke)
~/.local/bin/ga1a
```

If `~/.local/bin` is on PATH, simply run `ga1a`. The local `./ga1a` script inside the checkout targets Magnitude. Use `/live fast` for [real-time replies](ga1a_os/LIVE.md) or `/live checked` for a preview with a task check. Enabling live typing with `/live on` selects fast mode. To start at boot follow the [owner service and recovery checks](ga1a_os/AUTOSTART.md) before enabling the unit. Lingering starts the account's user manager and other enabled units at boot.

Omit `--keep-loaded` for the original 600-second idle unload. To change the policy later create or remove just the empty `~/.config/ga1a/keep-loaded` file. It applies on the next model start. The startup unit leaves an existing model running. For a service-owned idle model with no connected clients, stop the gateway, stop the idle model with `~/qwen4/qwen4 stop`, restart the startup unit, then start the gateway again. Check the actual process flags and get fresh credentials. Avoid stopping a model in use. A manually started model must be stopped separately when idle.

The installer refuses an occupied pilot or existing units. For upgrades follow the [versioned installer guide](ga1a_os/PACKAGE.md) with a new release number. The launcher and runtime inventory are checked together. Back up and update the runtime launcher and installed package as a matched pair. Do not substitute a new executable under a historical digest. Keep the original installation available for rollback. To prepare a separate clean target see the [minimal Linux overlay](ga1a_os/IMAGE.md) and [down72 build recipe](ga1a_os/REBUILD.md).

## Get the source

On GitHub, copy this repository’s HTTPS URL from **Code**. Run the following in Bash on the gateway host. Keep the source checkout separate from the installed `~/qwen4` runtime.

```bash
read -r -p "Repository HTTPS URL: " REPO_URL
git clone "$REPO_URL" Qwen4_Jetson_NX_16GB_GA1A
cd Qwen4_Jetson_NX_16GB_GA1A
```

For a new board, follow [rebuilding on another Jetson](#rebuilding-on-another-jetson) first. Cloning alone does not install the model. With an installed board, choose [browser chat](chat/LAN.md), [Cline](chat/CLINE.md), [other API clients](chat/LAN.md#coding-clients) or a tunnel below.

## Choose how to connect

Start with a working Jetson runtime. To open a private link on a phone or tablet and connect an editor or terminal to the same device, follow the [HTTPS browser and API guide](chat/LAN.md). The gateway is optional. Keep the model bound to loopback in every setup.

## One computer over SSH

On a Mac with Chrome and a running model, [Jetson Chat.command](Jetson%20Chat.command) starts an optional [Jetson-hosted chat](chat/README.md#jetson-chat-over-ssh) through the `jetson` SSH alias. It handles its own tunnel and keeps processing accepted requests when the laptop disconnects.

With OpenSSH on Windows, Linux or macOS, replace `jetson` with your configured SSH alias. Run the following in separate terminals if needed. Leave the second command running. It binds only on your computer.

```sh
ssh jetson '~/qwen4/qwen4 start'
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8094:127.0.0.1:8094 jetson
```

Open `http://127.0.0.1:8094/` for the runtime's own web UI or use `http://127.0.0.1:8094/v1` with model `qwen4`. This tunnel gives local programs access to the whole server without a separate API key. Use a trusted machine. Control-C closes the tunnel. The model stays available on the board. To stop an idle runtime, use `ssh jetson '~/qwen4/qwen4 stop'`.

## Inference profiles

On the board, `~/qwen4/qwen4 status` reports the running profile. `~/qwen4/qwen4 start` remembers the last selection. The upgraded reference Jetson now remembers **boost72** (32K, four proposals). This requires the [qualified SM87 build](jetson/speed71/README.md). A new checkout still ships with the earlier **boost** selection. Use **boost** for rollback or before running an older experiment that checks its manifest. Use **t7** for the previous 32K build, **wide** for T7 at 48K or **fast** for T6 at 32K. To switch when all users are idle, close the gateway and run the following on the board, replacing `wide` with your choice.

```sh
~/qwen4/qwen4 stop
~/qwen4/qwen4 start wide
~/qwen4/qwen4 status
```

Restart the gateway and update any editor context setting. A profile change affects every client and leaves board power settings alone.

## On a Mac with an installed Jetson

Use a key-authenticated SSH alias named `jetson` in your own SSH configuration. The loopback-only server lives in `~/qwen4` on that account. Use port 8094 for chat and reserve 18094 for isolated tests. Keep the server private.

| Launcher | Purpose |
| --- | --- |
| [Projects.command](Projects.command) | Choose a registered checkout by alias |
| [Project-Chat.command](Project-Chat.command) | Choose any Git repository through Finder |
| [Qwen4.command](Qwen4.command) | Open the latest local GA1A chat with browser folders. Use `--raw` for the runtime's built-in web interface. |
| [Jetson Chat.command](Jetson%20Chat.command) | Open the current helper on the board. Unchanged versions reconnect to the same chat. [Rejoin an older conversation](chat/README.md#jetson-chat-over-ssh). |
| [Project-Context.command](Project-Context.command) | Prepare a bundle locally and review it before use |

Project Chat uses Python 3 with SQLite 3.43+ and FTS5, Git, SSH and a modern browser. Node is optional for local token estimates. The optional English vector helper uses Swift and the Mac NaturalLanguage framework. From this repository root run:

```sh
./Qwen4.command --no-browser
./Qwen4.command --power-status
ssh jetson '~/qwen4/qwen4 status'
python3 -B projects.py list
```

The server remembers its last profile. To change, stop the idle server with `./Qwen4.command stop` and select `./Qwen4.command --boost72` for the faster 32K build on an upgraded device, `--boost` for the earlier 32K build, `--t7` for the previous 32K build, `--wide` for T7 at 48K or `--fast` for T6 at 32K. Stopping affects the shared inference process. No background service or reboot is needed. See the [chat guide](chat/README.md).

## Optional Mac workload registry

Register roots once on your Mac. Aliases and paths live in `~/.config/qwen4/projects.json` with mode 0600. Re-register an alias after moving a checkout. Use a trusted Git project root. These examples use a generic name.

```sh
python3 -B projects.py add demo "/path/to/a/git/checkout"
python3 -B projects.py bench demo
python3 -B projects.py chat demo
```

**bench** prompts for a search, updates the local index and reports aggregate sizes and times for both excerpt budgets. It never submits source or requests inference. For approximate token counts, run `./project_context/fetch_vocab.sh` once against the pinned installation. This reads tokenizer data and writes `~/.local/share/qwen4/vocab.json`. It checks token order against the recorded model at counting time. **chat** opens the selected project. Preview on the Mac before sending data to the Jetson. The optional file `~/.config/qwen4/control-socket` selects an existing SSH control socket under the account's .ssh directory.

## Rebuilding on another Jetson

This snapshot targets the Orin NX 16 GB, SM87 and the [recorded software versions](HARDWARE.md). It assumes a compatible Linux/CUDA installation. It is not a portable binary installer. Use a separate device or empty installation for a rebuild. Never overwrite your serving directory or preserved results.

1. Provision `~/qwen4` on the remote account. Create `.venv` there with Python and Ninja, or export `QWEN4_VENV` to select a compatible environment. Use the original CMake flags from [build.sh](results/2026-12-12/build.sh). That historical command cloned the latest source at the time. Check out the [pinned commit](snapshots/2026-12-12-boost/upstream) before configuration.
2. Copy the contents of [jetson](jetson/) into that remote directory and the [CUDA experiments](dot-experiment/) under its dot-experiment directory. Obtain the GGUF shards and matching Q8 draft from their upstream providers. See [quality and storage](QUALITY_AND_SSD.md), the [download scripts](results/2026-12-12/), and [active checksums](snapshots/2026-12-12-boost/weights.sha256). Keep the files in models/.
3. Follow the [build runbook](CODING_RUNBOOK.md) through [round seven](ROUND7.md), then rebuild and verify the [new boost profile](CODING_RUNBOOK.md#boost-with-four-draft-proposals). Each stage relies on earlier objects, including T4 through T6. Review and qualify a different compiler or library build before pinning its digests. Never turn off the integrity check just to get the launcher running.
4. Verify loaded library paths, correct answers, temperature, memory and speed on synthetic tasks first. Preserve the previous profile and keep the device reachable. See [future model checks](portability/README.md).

This release was tested with the existing deployment. A clean installation on a second board has not been verified.
