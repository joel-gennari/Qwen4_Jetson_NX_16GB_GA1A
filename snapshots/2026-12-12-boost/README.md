# Verified boost snapshot · 2026-12-12

The live installation used IQ1_M, an IQ4_NL mapped table, Q8 DFlash2 at depth three, router r6, the compact sampler, shortlist and T7. The [equivalent T7 profile](../../jetson/profile.t7) uses one 32,768-token slot, batch 1,024 and 512-node CUDA graph chunks. [Wide](../../jetson/profile.wide) uses 49,152 and a physical batch of 512. Thinking defaults off.

## What was saved

- The Jetson holds an independent copy of the three active weights and runtime under `~/qwen4/snapshots/2026-12-12-boost/runtime`. See the [verification receipt](verified), [exit](exit), [thermal samples](thermal.csv), [weights](weights.sha256), [software](runtime.sha256), [links](links), [revision](upstream) and [loaded paths](loaded). All files passed SHA-256 checks. A second copy on the same SSD cannot protect against device loss.
- A private Mac archive passed [archive verification](archive.sha256) and all 34 regular runtime file checks. It omits weights and stays outside Git. The [auto-8k rollback](../2026-12-12-auto/README.md) was also retained.
- All [609 historical result files](results.sha256) are included. For publication 98 scripts or path records use generic directories and workload guards. The other 511 files are byte-identical. No measured answers, CSVs or TSVs changed. The earlier local set matched all 181 nonempty device JSONL, CSV, TSV and telemetry files checked in the benchmark directories. One abandoned original trial had zero bytes and no measurements.
- The [capture procedure](capture) is a historical record for the qualified installation and refuses an existing destination. No chat state was captured. The backup includes the original deployed launchers. Portable source uses a configurable Python environment.

## Recovery

For ordinary rollback, stop idle chat and select --fast for T6, --project for T5 or --auto for 8K. Use `--t7` for T7 with the current launcher. Only the saved launcher below calls T7 boost. This snapshot predates the four-proposal build.

For recovery on the same Jetson allow at least 26 GB free. Stop other inference processes before launching. Run on the Jetson:

```sh
set -e
cd ~/qwen4/snapshots/2026-12-12-boost/runtime
sha256sum -c ../runtime.sha256
sha256sum -c ../weights.sha256
find . -type l -printf '%p -> %l\n' | sort | diff - ../links
work=$(mktemp -d "$HOME/qwen4-recovery-XXXXXXXX")
cp -a . "$work/"
cd "$work"
export LD_LIBRARY_PATH="$work/llama.cpp/build/bin:/usr/local/cuda/lib64"
./qwen4 start boost
printf '%s\n' "$work"
```

Stop with `./qwen4 stop` from the recovery directory. The ordinary launcher targets the original directory. The backup was hash-verified without stopping the live service. Recovery boot and a clean-room build were not tested.
