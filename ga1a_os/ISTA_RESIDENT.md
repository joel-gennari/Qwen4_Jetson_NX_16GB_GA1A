# Resident ISTA 64K

**ISTA 64K Quick is the default on the reference Jetson.** The [owner service](ga1a-ista.service) loads the verified IQ2_S build once and keeps it available after logout. Each workstation has a separate conversation. Closing the terminal discards that conversation and leaves the model and text API ready. The [comparison](../jetson/ista144/README.md) covers the 32K FP16 fallback and 64K Q8 default.

Run `ga1a doctor` on the workstation. Look for **ISTA resident**, **65,536 context** and **Gateway Ready**. Use `ga1a`, `ga1a chat` or pipe a plain question to `ga1a ask`. See [model selection](PROJECT.md#model-selection) for thinking modes and paired edits.

## Connect

The [text gateway](ista_gateway.py) listens only on Jetson loopback. To display its base URL and bearer key, use a private interactive SSH terminal on the Jetson.

```sh
cd ~/.local/share/ga1a-ista/current
python3 -IB ga1a_os/ista_resident.py status
python3 -IB ga1a_os/ista_resident.py access
```

Forward the displayed port from your workstation. Replace both occurrences of PORT with that number.

```sh
ssh -N -L 127.0.0.1:PORT:127.0.0.1:PORT jetson
```

Use the displayed URL and key in a trusted text client. Choose `ista64`. Clients previously pinned to `ista32` should use the ID returned by model discovery. The aliases `qwen4` and `qwen4-off` keep older text clients compatible and still run ISTA. Requesting a different model name cannot switch weights. Access rotates whenever the service restarts. Never forward the engine port or copy the access file.

| Request | Behaviour |
| --- | --- |
| `GET /ga1a/v1/models` | Authenticated model discovery |
| `POST /ga1a/v1/chat/completions` | Text messages, streaming or JSON. Quick by default. Set `ga1a_thinking` to `standard`, `deep` or `ultra` for reasoning. |
| `POST /ga1a/v1/chat/completions/input_tokens` | Count the rendered request against the 64K slot and reply reservation |
| `GET /ga1a/v1/usage` | Recent counts and outcomes without message text |

Use `/v1` for the same model and completion routes without added prompt guidance. Both paths enforce the ISTA sampling and token limits. The API shares the single inference slot with terminal replies, live drafts and Moon Duel. An overlapping request can get HTTP 409. Retry after the first request finishes. Chat history belongs to the caller. There is no browser, function calling, tool execution or review UI on this gateway.

## Switching and recovery

- Use `ga1a --qwen4` or `/model qwen4` for the original boost72 model, its browser and editor integration. `/model ista` selects the older 8K configuration. Use `/model ista32` for the original 32K FP16 cache at batch 512. All three require sole use of an idle device. A switch unloads one model before loading the other. Allow time for weight checks and startup.
- Return with `/model ista64` or exit the temporary session to restore resident ISTA. End any Qwen4 browser and API activity first. If Qwen4 is still busy, the owner leaves it running. Close those clients and reopen the workstation when idle.
- Run `systemctl --user status ga1a-ista.service` on the Jetson after a failure. The service owns `~/qwen4/runs/lock` and the private gateway lock. Do not run an isolated trial on its port or remove a lock. The [guard](ista_guard.py) runs the pinned one-second monitor and bounds local telemetry to an hour in the private runtime directory. At 75 °C or below 1,200 MiB available, it stops the model. Check cooling, memory and other jobs before restarting. If no model or gateway is running and the board is safe, use `systemctl --user start ga1a-ista.service`, then the status command above.
- The release in `~/.local/share/ga1a-os/current` remains signed 1.13.0. Its original headless commands and on-device terminal target Model 1. Use the add-on commands for ISTA. The workstation launcher must be updated separately.

## Upgrade a resident installation

Use a trusted source checkout on the workstation. Close all workstations and API clients. Confirm the existing resident and its enabled service with `ga1a doctor` and the status command above. The reference previously pointed to `r141c`. Check your own current revision before using the commands. The [switch helper](../tools/switch_ista.py) requires two private, verified directories, the expected current link and a matching service unit. It checks the active slot before taking it offline. If activation fails it attempts to restore the previous installation.

```sh
ssh jetson 'readlink ~/.local/share/ga1a-ista/current'
python3 -B tools/stage_ista.py | ssh jetson '
  set -eu
  umask 077
  cd ~/.local/share/ga1a-ista
  mkdir r144
  cd r144
  tar -xf -
  sha256sum --quiet -c manifest.sha256
  systemd-analyze --user verify ga1a_os/ga1a-ista.service
'
ssh jetson 'python3 -IB - r141c r144' < tools/switch_ista.py
```

Update the [workstation launcher](PROJECT.md#install-the-workstation-launcher) on each computer. Check `ga1a doctor`, `ga1a ready`, a new chat and gateway model discovery. Renew the access details. To restore the previous resident installation on an idle machine, reverse the two checked directory names with `ssh jetson 'python3 -IB - r144 r141c' < tools/switch_ista.py`. A normal `/model ista32` session keeps the 64K installation in place.

## Install on a qualified reference system

This private add-on is separate from signed GA1A releases. It requires the [reference boost72 units](AUTOSTART.md), existing user lingering, the [prepared ISTA files](PROJECT.md#model-selection) including the Round 134 router, and a verified idle Qwen4 service. Setup does not download these files. Use a trusted main checkout and a new directory. Do not overwrite an existing installation. From the workstation, stage the allowlisted files over SSH.

```sh
python3 -B tools/stage_ista.py | ssh jetson '
  set -eu
  umask 077
  mkdir ~/.local/share/ga1a-ista
  cd ~/.local/share/ga1a-ista
  mkdir r144
  cd r144
  tar -xf -
  sha256sum --quiet -c manifest.sha256
  systemd-analyze --user verify ga1a_os/ga1a-ista.service
  python3 -IB ga1a_os/ista_resident.py check'
```

On the Jetson, check the existing service, then migrate under the idle checks. The new service reports ready only after the model, arithmetic and authenticated API probes pass.

```sh
set -e
cd ~/.local/share/ga1a-ista
systemctl --user is-enabled ga1a-reference.service
test ! -e ~/.config/systemd/user/ga1a-ista.service
ln -s r144 current
cd current
install -m 600 ga1a_os/ga1a-ista.service ~/.config/systemd/user/
systemctl --user daemon-reload
python3 -IB ga1a_os/ista_resident.py migrate
python3 -IB ga1a_os/ista_resident.py status
```

Verify fresh terminal connections, live replies and API access. Enable only after they pass. The following commands change only the two owner units. No root access or reboot is needed.

```sh
systemctl --user enable ga1a-ista.service &&
systemctl --user disable ga1a-reference.service
systemctl --user is-enabled ga1a-ista.service
systemctl --user is-active ga1a-ista.service
```

## Roll back

Close workstation and API sessions. Check the current owner before proceeding. From a running, idle resident installation, the rollback command verifies the ISTA service and slot before stopping it, checks boost72 and restores the original authenticated gateway. If a failed migration already restored Qwen4, skip the rollback command and verify the original gateway before changing the units.

```sh
set -e
cd ~/.local/share/ga1a-ista/current
python3 -IB ga1a_os/ista_resident.py rollback
systemctl --user is-active ga1a-reference.service
systemctl --user enable ga1a-reference.service
systemctl --user disable ga1a-ista.service
mv ~/.config/systemd/user/ga1a-ista.service ../ga1a-ista.service.disabled
systemctl --user daemon-reload
cd ..
mv current previous
```

Check `ga1a doctor` and [renew Qwen4 access](HEADLESS.md#connect). Use `ga1a --qwen4` to stay on Model 1. Without the add-on, the workstation still tries to load ISTA temporarily on a normal launch.
