# Reference Jetson startup and recovery

16 December 2026 · GA1A 1.4.0 · existing JetPack installation · boost72

**Configured, awaiting a live start and reboot test.** The owner requested unattended startup. The [gateway unit](ga1a-reference.service) is enabled under the owner's default target. [Lingering](https://www.freedesktop.org/software/systemd/man/256/loginctl.html) changed from no to yes. It starts the owner's user manager during boot and keeps it available after logout. This applies to the account's other enabled user units too. No root daemon, network configuration, firmware, power, SSH or kernel changes.

The [startup unit](ga1a-reference-start.service) takes the trial lock, requires the saved boost72 profile and calls the existing launcher's idempotent start once. The launcher checks the production manifest and refuses a competing model. Its child cannot inherit the experiment lock. The gateway attaches to that model on loopback, verifies the inventory including weights and checks the loaded libraries. Allow time for hashing. A unit marked active alone cannot prove readiness.

Keep the separate engine copy dormant. The [packaged unit](ga1a.service) owns a different runtime and must stay disabled on this machine. The reference units are outside the installer and the immutable release. Neither restarts a deliberately stopped model during a trial. The startup unit may remain active (exited) after the model stops. Check the actual process with the launcher.

## Evidence and next checks

- The existing attached gateway passed the browser, editor and two rejection checks before GPU testing. The Jetson reported its wireless link up, wired link down, NVIDIA USB device mode active and serial logins active on ttyGS0 and ttyTCU0. No Mac USB link has been qualified.
- The installed units matched both source digests and passed `systemd-analyze --user verify`. The user manager reported the gateway enabled in its default target and lingering enabled. [Disposable tests](test_autostart.py) on the Jetson confirmed refusal on a changed profile or busy lock, one start on success and propagation of launcher failure. No production launch, reboot or speed comparison was part of these tests.
- Wait for the owner to finish all GPU tests and give the go-ahead. Never interfere with a test runner's restoration. Confirm SSH, idle restored boost72, the experiment lock, temperature, free RAM, space and the [device checklist](../AGENTS.md#run-jetson-experiments-safely). Check for an existing gateway before starting another. Preserve an active session. If a manual gateway returned, arrange an idle handoff first.

## Check the service

These commands run on the Jetson as the owner. Inspect status first. Only start after the checks above, when the existing gateway is absent.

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

## Prove a second route before reboot

1. Keep the working SSH session and normal Jetson DC power. Connect a known data cable directly from the Mac to the carrier's [USB-C device port](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/hardware_layout.html). Confirm the Mac sees a USB serial device and a new network interface. Check the route to the documented USB address actually uses that interface. Use the existing SSH identity and pinned board host key. Compare the boot ID privately over both links. Verify a serial login separately. No need to disable Wi-Fi.
2. If USB Ethernet is unavailable, test USB serial and use wired Ethernet to the router as another route. Verify its address and host key separately. Both USB device functions rely on a working Linux stack. For early boot diagnostics verify the physical carrier and its debug header against the vendor specification before attaching a compatible USB-to-TTL serial adapter. The current kernel console is configured at 115200 baud.
3. Schedule a supervised reboot only after checking recovery, user consent and idle state. All SSH sessions and tunnels will drop. Confirm a new boot ID, then use service timestamps relative to first login to prove unattended startup. Repeat the model, gateway, authentication and tunnel checks. Record time to readiness, available RAM and first response. A login that starts the user manager can mask a boot failure.
4. Before minimal Linux work, use a separate test target, verified external NVMe and QSPI backups, tested restore and a supported [Ubuntu recovery host](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/IN/QuickStart.html). Force Recovery uses USB for provisioning and provides no SSH shell. Follow [image preparation](IMAGE.md) for that separate qualification.

## Undo unattended startup

On the Jetson, `systemctl --user disable ga1a-reference.service` removes the next boot activation without stopping current work. Stop just an idle gateway with `systemctl --user stop ga1a-reference.service`. Stopping the startup unit can terminate a model launched in that unit. Leave it alone while serving. If no other user services rely on lingering, restore the previous setting with `loginctl disable-linger "$(id -un)"` after work is safely stopped. Disabling lingering can affect every user service at logout.

To reproduce the configuration on this qualified reference installation only, install both reviewed reference unit files into the owner's `~/.config/systemd/user/` without overwriting existing units. Verify their hashes and syntax, run `systemctl --user daemon-reload`, `systemctl --user enable ga1a-reference.service` and `loginctl enable-linger "$(id -un)"`. Inspect the default target and repeat the checks above.
