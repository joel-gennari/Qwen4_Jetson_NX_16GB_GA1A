# One GA1A package for both Jetson setups

This private Python zipapp installs the headless controls, worker, browser and gateway in the owner's account. Use the same file on a provisioned NVIDIA minimal Linux system or on an existing compatible JetPack installation. It leaves the boot image, system services, model files and external inference runtime untouched. No network access or elevated privileges are needed to install the package.

## Build and transfer privately

From the trusted source checkout with Python 3.10+ including zlib, build into an existing private directory. Pick a new numeric version for each change.

```sh
mkdir -p build
python3 -B -m ga1a_os.package build build/ga1a-1.4.0.pyz --version 1.4.0
```

Keep the printed SHA-256 separately. The builder refuses to replace an existing path. This bundle includes the current chat interface, which has an outstanding local exclusion in the release audit. Keep it local to the owner and clear all release checks before any distribution. Never include credentials or copies of model data.

The zipapp contains executable Python. Transfer it privately and compare its entire SHA-256 against the trusted build record **before running it**. On Linux use `sha256sum ga1a-1.4.0.pyz`. On macOS use `shasum -a 256 ga1a-1.4.0.pyz`. Embedded checksums catch damage but cannot authenticate a replacement installer.

## Install and check

Keep the zipapp outside the installation directory. Run as the intended owner with a private home directory. The default destination is `~/.local/share/ga1a-os`. To rehearse on a disposable system, append `--root /absolute/path/to/a/new/directory` to each installer command. Choose a dedicated local path outside Git with no symlinks. Use a separate location for user data, worker queues and workspaces.

```sh
python3 -B ga1a-1.4.0.pyz install
python3 -B ga1a-1.4.0.pyz verify
(
    cd "$HOME/.local/share/ga1a-os/current" || exit 1
    python3 -B -m ga1a_os.headless --help
    python3 -B -m ga1a_worker --help
    python3 -B chat/lan.py --help
)
```

Use `-B` to avoid writing bytecode in the verified tree. The installer checks every packaged file against its digest. It stages new files under `releases/` and switches `current` with one rename after verification. It does not start the server or validate the external engine. The [headless check](HEADLESS.md) needs a separate, trusted qualified runtime. Keep the server on loopback. HTTPS access is optional and needs Caddy. Read [the module guide](MODULES.md) before enabling anything.

## Upgrade, recover and uninstall

Newer owner installations include [release checks and commands for verified upgrades and rollback](UPDATES.md). Keep these archive commands available for older versions and recovery.

Stop using the package and leave its directory before changing versions. Keep each matching trusted zipapp. After checking the new archive's digest, use its `install` and `verify` commands. An interrupted upgrade before the switch leaves the previous selection intact. Retry with the same archive to finish an incomplete switch. Unpublished temporary directories left by abrupt process termination are ignored. Inspect them manually. Power-loss recovery needs separate device qualification.

```sh
python3 -B ga1a-1.4.1.pyz install
python3 -B ga1a-1.4.1.pyz verify
python3 -B ga1a-1.4.0.pyz rollback
python3 -B ga1a-1.4.0.pyz verify
python3 -B ga1a-1.4.1.pyz uninstall
```

Rollback rechecks the previous installed version against its own archive. Uninstall removes only that archive's verified release. Removing the active version also clears `current`. Other releases and the private installation directory remain. Any missing, edited, added or linked file in the requested release requires inspection before removal. Preserve changed files separately. Reinstalling an identical version is safe. Use a new version number to ship different contents.
