# Reference Jetson startup and recovery

**19 December update.** [Resident ISTA 32K](ISTA_RESIDENT.md) now owns startup on the reference device. The original units below are retained for temporary Qwen4 sessions and rollback. Do not enable both gateways at boot.

16 December 2026 · GA1A 1.4.2 · existing JetPack installation · boost72

**Reference installation.** The owner requested unattended startup. The [gateway unit](ga1a-reference.service) is enabled under the owner's default target. [Lingering](https://www.freedesktop.org/software/systemd/man/256/loginctl.html) changed from no to yes. It starts the owner's user manager during boot and keeps it available after logout. This applies to the account's other enabled user units too. No new root daemon, firmware, power, SSH or kernel changes. The owner added a separate wired LAN profile.

The [startup unit](ga1a-reference-start.service) takes the trial lock, requires the saved boost72 profile and calls the existing launcher's idempotent start once. The launcher checks the production manifest and refuses a competing model. Its child cannot inherit the experiment lock. The gateway attaches to that model on loopback, verifies the inventory including weights and checks the loaded libraries. Allow time for hashing. A unit marked active alone cannot prove readiness.

Keep the separate engine copy dormant. The [packaged unit](ga1a.service) owns a different runtime and must stay disabled on this machine. The reference units are outside the installer and the immutable release. Neither restarts a deliberately stopped model during a trial. The startup unit may remain active (exited) after the model stops. Check the actual process with the launcher.

## Live qualification

The installed units matched both source digests and passed `systemd-analyze --user verify`. [Disposable tests](test_autostart.py) confirmed refusal on a changed profile or busy lock, one start on success and propagation of launcher failure.

**Wake failure.** After GPU testing, the idle manual gateway was detached. The startup service reused the running boost72 process. The new session appeared after about 30 seconds. The browser, editor and access-denial checks passed. On the first completion from sleep, the periodic health check timed out and the gateway exited, disconnecting the client. The model finished waking. The previous three-second network timeout was too short for this transition.

**Repair.** The private 1.4.2 package gives only the periodic health and properties requests up to 60 seconds each. Interactive status and startup polling retain their three-second timeout. Model identity and library mismatches still fail. Only `ga1a_os/headless.py` changed in the installed payload. Retain the verified 1.4.0 archive and release for [rollback](PACKAGE.md#upgrade-recover-and-uninstall). The running server remained unchanged. The new gateway attached in about 35 seconds. A guarded warm request returned the correct one-word answer in 5.6825 s, with 113 output tokens across the workflow, at least 2,223 MiB available and a peak of 45.281 °C. This checks connectivity only.

**Supervised reboot.** The owner issued a normal reboot from the serial console. A changed boot ID confirmed the restart. The owner manager started at 10.844 s and the model unit began at 10.844 s, before the first SSH authentication at 22.045 s. Other SSH clients connected during startup. The model launcher completed at 33.718 s. The gateway reported ready at 67.008 s. These are Linux monotonic times since boot. Separately, the Mac observed roughly 38 seconds of wired SSH downtime including shutdown. One 32K boost72 process ran in the startup service group, listening on loopback. Package integrity, profile, library hashes, browser and editor authentication, both anonymous refusals and the wired tunnel passed. A guarded request returned the correct word in 5.6411 s with 113 output tokens, minimum 2,228 MiB available and peak 45.218 °C.

**Actual wake and terminal.** Allowed the production model to sleep after its normal 600 seconds of inactivity. A guarded authenticated completion from confirmed sleep returned the correct word after 26.2998 s (113 output tokens, 29 guard samples, 45.437 °C peak, 2,199 MiB minimum available). After another monitor interval the same gateway process, model process and session file remained. Authentication and both denial checks still passed. The monitor fix protects request continuity. The wake delay remains. The terminal streamed the exact synthetic answer on the awake model and accepted `/new` and `/exit` (8 samples, 45.593 °C peak and 2,219 MiB minimum available).

**Artifact checks.** The private installer matched the checkout across 71 payload files. Verify the local builds with `shasum -a 256 build/ga1a-1.4.2*`. The [overlay](IMAGE.md) is for a separately provisioned system.

| Artifact | SHA-256 |
| --- | --- |
| ga1a-1.4.2.pyz | `0e6a21c74ac2df8f0b598d29d6577272ed8a6dc45e661cbcfc004000b5b92a31` |
| ga1a-1.4.2-overlay.tar | `b34556849321231d65bfe23f9d65e93c6eb522ef8ef3c261158a13fcd764eaaf` |

## Terminal chat

Run `ga1a` in Mac Terminal or after signing in on the Jetson. The blue welcome screen shows model readiness and context size. Type one message per line and press Return. Use `/status` to check the service, `/new` to start a fresh conversation and `/exit` to leave the model running. Ctrl-C during a reply closes the client request. The server may take time to release the slot. From 1.6 the [live preview](LIVE.md) can send unsent text to the Jetson while you type. Use `/live off` for submitted messages only. The reference board now keeps the model loaded. The sleep test above describes the previous policy.

The [Mac launcher](../GA1A.command) uses the verified SSH alias. The [Jetson client](terminal.py) reads the private session on the Jetson and streams visible text through the local editor API with answer thinking off. It keeps complete turns in memory and never executes output. An interrupted reply stays out of the next request. Terminal scrollback may still contain text. Exit Linux sessions on shared consoles. Keep the shell login independent so it remains usable during maintenance.

Version 1.6 bundles the Jetson client. Use the [owner installer](../SETUP.md#install-the-owner-tools) for the current launcher. The remaining instructions in this paragraph refer to the historical 1.4.2 archive only. On the reference pair each is installed as `~/.local/bin/ga1a` with mode 0700. To reproduce after verifying a trusted checkout and the SSH host, copy the respective file to an unused path under the owner's private bin directory and make it executable. Remove only those copies to undo. Keep the Jetson client alongside a compatible installed release. From the Mac, `./GA1A.command` works even if the Mac copy is outside PATH.

## Independent access

- **USB serial.** The Mac detected a Silicon Labs CP2102N bridge. The Jetson reported its console on ttyTCU0. The owner signed in through the serial terminal and applied the Ethernet profile. This port worked without USB networking. Connect with `screen /dev/cu.usbserial-110 115200` using the actual device name on this Mac. It can change after reconnecting. Press Return to see the login prompt. Use the local Linux account and enter the password privately. Run `exit` before closing the terminal. Keep normal DC power attached.
- **Router.** The wired controller originally showed NO-CARRIER. Moving the cable established a full-duplex gigabit link. Its original manually addressed profile was on a different subnet. The added NetworkManager profile `ga1a-router` uses IPv4 DHCP, autoconnect priority 10 and route metric 100 for the LAN. It ignores DHCP DNS and routes, has no default route and disables IPv6 on this profile only. Wi-Fi retains its default route. The original profile remains available. Check the wired address with `ip -br -4 addr` on the serial console. A router reservation is optional.
- **Verification.** The Mac compared the SSH host key and boot identity across both destination addresses. The wired address matched the wired adapter in the Mac ARP cache and the return route used Ethernet. The normal alias could also use the wire with both links on the same subnet. Success at both addresses does not establish independent Wi-Fi failover. The wired tunnel returned browser HTTP 200 and unauthenticated editor HTTP 401.
- **Rollback.** With serial access confirmed, the owner can use `sudo nmcli connection delete id ga1a-router` to remove just the added profile. Select the previous wired profile using `nmcli connection show` and `sudo nmcli connection up uuid "$OLD_UUID"` with its verified UUID. Expect wired SSH to disconnect during this change.

To target Ethernet from this Mac if the Wi-Fi address stops responding, obtain the current wired IPv4 address through the router or serial console. Use the existing verified host identity. Replace the value of `wired` below and stop if host key verification fails.

```sh
wired=REPLACE_WITH_WIRED_ADDRESS
known=$(ssh -G jetson | awk '$1=="hostname" {print $2; exit}')
ssh -o StrictHostKeyChecking=yes -o HostKeyAlias="$known" -o HostName="$wired" jetson
```

## Check the service

These commands run on the Jetson as the owner. Inspect status first. Follow the [device checks](../AGENTS.md#run-jetson-experiments-safely) and start only when the model host is available and a gateway is absent.

```sh
loginctl show-user "$(id -un)" -p Linger
systemctl --user is-enabled ga1a-reference.service
systemctl --user is-active ga1a-reference-start.service ga1a-reference.service
~/qwen4/qwen4 status
cd ~/.local/share/ga1a-os/current
python3 -EsB -m ga1a_os.headless status
```

```sh
systemctl --user start ga1a-reference.service
```

Wait for a fresh private session. Run `python3 -EsB -m ga1a_os.smoke` in the release directory. Verify one server, one 32K slot and the unchanged profile. Check the authenticated synthetic completion under the [pilot conditions](PILOT.md#rehearsal-conditions) only on an idle model. For later isolated trials, record whether the gateway was running and stop just the idle gateway first. After the trial restores the original model and releases the lock, start the gateway again if it was running and repeat the checks.

From a private Mac terminal, follow the [access instructions](PILOT.md). The first SSH command prints current credentials and exits normally. Run the printed forwarding command separately and keep that terminal open. A quiet terminal is expected. Use only the latest links and API key. Closing the tunnel leaves the service running. A gateway restart rotates credentials and can change ports. Never paste the output into chat or Git.

## Limits of this test

The observed UART bridge differs from the [reference carrier USB device mode](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/hardware_layout.html). Confirm the physical carrier, recovery connector and manufacturer procedure separately. A serial login needs a working OS. A console can help diagnose startup failures, but cannot restore corrupt storage by itself.

Before minimal Linux work use a separate test target, verified external NVMe and QSPI backups, a tested restore and a supported [Ubuntu recovery host](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/IN/QuickStart.html). Force Recovery uses USB for provisioning and provides no SSH shell. Follow [image preparation](IMAGE.md) for that separate qualification.

## Undo unattended startup

On the Jetson, `systemctl --user disable ga1a-reference.service` removes the next boot activation without stopping current work. Stop just an idle gateway with `systemctl --user stop ga1a-reference.service`. Stopping the startup unit can terminate a model launched in that unit. Leave it alone while serving. If no other user services rely on lingering, restore the previous setting with `loginctl disable-linger "$(id -un)"` after work is safely stopped. Disabling lingering can affect every user service at logout.

To reproduce the configuration on this qualified reference installation only, install both reviewed reference unit files into the owner's `~/.config/systemd/user/` without overwriting existing units. Verify their hashes and syntax, run `systemctl --user daemon-reload`, `systemctl --user enable ga1a-reference.service` and `loginctl enable-linger "$(id -un)"`. Inspect the default target and repeat the checks above.
