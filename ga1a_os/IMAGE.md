# Private GA1A overlay for NVIDIA minimal Linux

This step prepares one directory for an OEM to place on a **separate test system**. It contains the same private installer used on existing JetPack systems, a read-only preflight, these instructions and SHA-256 checks. It contains no boot image, inference binaries, weights, accounts or keys. It cannot boot a Jetson. Keep the bundle private pending the release audit of the chat interface and third-party terms.

## Build offline

Use a trusted checkout, an ordinary account, Python 3.10+ with zlib and a new private output directory outside Git. Keep the printed installer digest separately. Set `INSTALLER_SHA256` to those 64 hex digits.

```sh
out="$(mktemp -d)"
python3 -B -m ga1a_os.package build "$out/ga1a.pyz" --version 1.4.0
python3 -B -m ga1a_os.image build "$out/ga1a.pyz" "$out/ga1a.tar" --sha256 "$INSTALLER_SHA256"
```

Use a new version for changed contents. The builder checks the supplied digest, then reproduces the installer byte for byte from the same checkout and Python environment. It never runs the installer or any NVIDIA tools. Keep the printed tar digest in a trusted record separate from both files. Compare the whole archive against that record **before extraction**. Use `sha256sum` on Linux or `shasum -a 256` on macOS. Checksums inside an archive cannot authenticate it.

## Separate preparation host

Follow [NVIDIA's R36.5 root filesystem guide](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/RootFileSystem.html) for Ubuntu 22.04 on a dedicated x86-64 Linux host. Select the Jammy aarch64 minimal variant. The minimal system has no graphical desktop or initial OEM user wizard. Arrange a unique owner, SSH key access and serial login before first boot using an independently approved provisioning procedure. See [NVIDIA's default user guidance](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/SD/FlashingSupport.html). Never bake shared passwords, host keys or private keys into the payload.

On the host, verify NVIDIA's BSP provenance and exact release independently. Check the verified tar in a fresh temporary directory as an ordinary user. Set `BSP` to the separate Linux_for_Tegra path and `OVERLAY` to the verified tar path.

```sh
(
    set -e
    stage="$(mktemp -d)"
    tar -xf "$OVERLAY" -C "$stage"
    cd "$stage/opt/ga1a"
    sha256sum -c SHA256SUMS
    python3 -IB image.py check-host "$BSP"
)
```

The check inspects the host OS, BSP layout and vacant destination. It cannot certify the BSP, storage, recovery path or build dependencies. During separately approved image assembly, include only the verified `opt/ga1a` directory under a clean staged rootfs. Assign the directory and files to the intended unprivileged owner with modes 0700 and 0600 respectively. Ignore the archive's placeholder UID and GID. Never unpack over a live filesystem. Supply the matching NVIDIA drivers and CUDA 12.6 libraries separately, plus Python with SQLite and zlib, Bash, coreutils, procps, systemd and OpenSSH.

**Stop before any device changes.** Confirm physical module P3767-0000 and carrier P3768-0000 against the [R36.5 Quick Start](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/IN/QuickStart.html). Keep the standard configuration and preserve the reference board. Require explicit approval, tested serial access, a separate USB recovery host and data cable, verified off-device NVMe and QSPI backups and a demonstrated restore before flashing. Boot, service and power changes also require separate approval.

## After independent provisioning

From the new board's non-root owner account, verify SSH and independent serial access. Compare all staged files with the trusted extracted set, including the original installer digest. Then run these checks on the test board.

```sh
(
    set -e
    cd /opt/ga1a
    sha256sum -c SHA256SUMS
    python3 -IB image.py check-target
    python3 -IB ga1a.pyz install
    python3 -IB ga1a.pyz verify
)
```

The target check inspects Ubuntu, architecture, device tree, Jetson Linux release, CUDA runtime presence and basic utilities. Verify the CUDA version and driver compatibility separately. For a first installation set `TRUSTED_RUNTIME` to an existing owner-supplied, qualified boost72 installation. Allow space for its pinned files and a 2 GiB reserve. Use a fresh destination and keep hashing outside timed measurements.

```sh
(
    set -e
    cd "$HOME/.local/share/ga1a-os/current"
    python3 -EsB -m ga1a_os.headless copy --runtime "$TRUSTED_RUNTIME" --dest "$HOME/ga1a-engine"
    python3 -EsB -m ga1a_os.headless check --runtime "$HOME/ga1a-engine/runtime"
)
```

Follow `ga1a_os/HEADLESS.md` in the installed release for one foreground session with `--own-engine` on an idle system. From a second SSH login in that release run `python3 -EsB -m ga1a_os.smoke` and, once idle and awake, `python3 -EsB ga1a_os/smoke_module.py "$(mktemp -d)/test"`. Leave the optional user service disabled during preparation. Inspect failures before retrying. Stop the test session before changing releases. Use the matching trusted zipapps and installed `ga1a_os/PACKAGE.md` for rollback and uninstall. Preserve owner apps, workspaces and model files.

Qualification still requires both clean JetPack and minimal targets. Verify unattended headless readiness and authenticated access across an approved restart, resource refusals, module cancellation, upgrade, rollback and removal. Compare cold boot to ready, loaded RAM, first text, sustained generation and verified work under matched conditions. A successful archive build establishes none of those results.
