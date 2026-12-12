# Working Qwen4 snapshot · 2026-12-12

**Baseline** auto-8k. It used IQ1_M, Q8 DFlash2 depth 3, automatic 8 / 48 prompt lookup for edits, 8,192 context and the shortlist library on ordinary MAXN. [Original results](../../results/2026-12-12/auto-03/comparison.tsv) and [running file list](loaded) describe the baseline.

- The complete installation needed to serve that profile is copied under `$HOME/qwen4/snapshots/2026-12-12-auto/runtime` on the Jetson. It includes **independent copies** of the three active weight files, executable, libraries, scripts and profiles. Software and model files were verified with SHA-256. This is a rollback point on the same NVMe. It cannot protect against disk failure or erasure.
- A separate private backup holds the compiled runtime without weights. Both hosts verified the [archive hash](archive.sha256). The archive is locally retained outside Git. The [weights](weights.sha256) can be recovered from the originals or downloaded using the pinned records. The other experimental quants, private messages, system CUDA installation, operating system, QSPI and boot setup are outside this snapshot.
- The [capture script](capture) refuses to reuse a snapshot directory. The server was awake during file inventory. The captured files represent the installation, not in-memory chat state.

## Normal rollback

The tested pre-optimisation auto profile is also retained as `profile.auto`. Stop the current chat first. From the Mac checkout run `./Qwen4.command stop` then `./Qwen4.command --auto`. This selects the original automatic library paths on the existing installation. Open a new conversation if the client still holds old state.

## Recovery independent of the live files

For a damaged installation use a fresh working copy. From the Mac, stop the server with the launcher and connect via `ssh jetson`. On the Jetson check disk space for another 24 GB and run the following. It leaves the snapshot unchanged.

```sh
set -e
cd ~/qwen4/snapshots/2026-12-12-auto/runtime
sha256sum -c ../runtime.sha256
sha256sum -c ../weights.sha256
find . -type l -printf '%p -> %l\n' | sort | diff - ../links
work=$(mktemp -d $HOME/qwen4-recovery-XXXXXXXX)
cp -a . "$work/"
cd "$work"
export LD_LIBRARY_PATH="$work/llama.cpp/build/bin:/usr/local/cuda/lib64"
./qwen4 start auto
./qwen4 status
printf '%s\n' "$work"
```

The saved launcher invokes the private router and shortlist libraries from its own directory. The explicit library path above keeps the remaining runtime on the restored copy despite the compiled RUNPATH. Use `./qwen4 stop` from that same recovery directory to stop it. To access it from the Mac while running independently, use `ssh -N -L 127.0.0.1:8094:127.0.0.1:8094 jetson` and open the [loopback chat](http://127.0.0.1:8094/). Use the normal launcher again once the original install is repaired.
