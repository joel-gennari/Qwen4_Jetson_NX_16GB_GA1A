# Private headless GA1A

**Using the default ISTA 32K model?** See [resident ISTA and its text API](ISTA_RESIDENT.md) for status and access. The commands below target the original Qwen4 gateway.

Use the [single installer](PACKAGE.md) on the qualified Orin NX 16 GB with Jetson Linux R36.5.0 and CUDA 12.6. Run as the owner, never root. Keep the package, runtime, credentials and workspaces separate. Python 3.10+, SQLite, procps, Bash, coreutils, loopback networking, NVIDIA libraries and the matching model files are prerequisites. Keep SSH available. No desktop, browser on the Jetson, public listener or Mac service is required.

## Use an existing installation

Start in the installed release. Disable bytecode writes to keep release manifests clean. Use a trusted runtime that already has boost72 running.

```sh
cd ~/.local/share/ga1a-os/current
python3 -EsB -m ga1a_os.headless check --runtime ~/qwen4
python3 -EsB -m ga1a_os.headless status --runtime ~/qwen4
python3 -EsB -m ga1a_os.headless serve --runtime ~/qwen4
```

Each check or serve hashes all engine inputs including about 23 GB of weights. Do that outside benchmarks. Status checks controls, libraries, the running process and health, skipping the model hashes. This mode leaves the existing server under its original owner's control.

## Connect

In a second interactive SSH session from the same release directory run

```sh
python3 -EsB -m ga1a_os.smoke
python3 -EsB -m ga1a_os.headless access
```

Run the displayed SSH forward on the client, substituting your configured host for jetson. Open the private browser link or use the printed API base, key and model qwen4 or qwen4-off. Treat every printed link and key as a secret. Review requires the separate link. Credentials rotate on restart. Keep the tunnel open. Remote traffic travels over SSH. Closing a tunnel does not stop the headless process. To close just an attached session use `python3 -EsB -m ga1a_os.headless detach` in the release directory. The underlying raw model port is local and trusts local users. Keep this single-owner machine private.

The editor supports explicit workflows with automatic idle review disabled for this launcher. Browser history and worker jobs remain separate. Use the installed worker with `python3 -EsB -m ga1a_worker --help`. No saved plan runs automatically. See [optional modules](MODULES.md). If optional HTTPS is needed, run the packaged chat/lan.py launcher separately with a trusted Caddy installation.

## Separate runtime for a provisioned system

Use only your own compatible, verified builds and model data, subject to the included third-party notices. From the installed release, supply the path to an owner-provided reference runtime and an unused destination with at least 2 GiB free beyond the copied data.

```sh
python3 -EsB -m ga1a_os.headless copy --runtime ~/qwen4 --dest ~/ga1a-engine
python3 -EsB -m ga1a_os.headless check --runtime ~/ga1a-engine/runtime
python3 -EsB -m ga1a_os.headless serve --runtime ~/ga1a-engine/runtime --own-engine
```

The new directory contains only the verified pinned files, library links and an empty runs directory. The last command requires a free model host. It starts and owns one model, refuses competing inference and closes its own child on exit. Use Control-C or SIGTERM for shutdown. Avoid shell aliases, injected libraries and extra binaries. Checksums cover the listed files only. Trust the runtime source, its parent directories and the operating system. Use the isolated --trial port only under the experiment guard.

The packaged ga1a.service is an optional **user** unit template for a separately provisioned target with the paths above. It is never enabled by installation. Before unattended use, qualify owner login and user service startup after boot, SSH, recovery and the full smoke test after restart. A running user manager is required outside login sessions. Keep the existing board's services unchanged. Stop GA1A before switching releases or removing a verified release. Never remove an owner's engine, credentials or workspace during an upgrade.
