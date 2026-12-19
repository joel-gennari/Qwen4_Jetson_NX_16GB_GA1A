# GA1A control and rollback

**Current owner.** [Resident ISTA 32K](../ga1a_os/ISTA_RESIDENT.md) now uses the former trial port and experiment lock. The intake checks below describe the original Qwen4 fallback. Never start an isolated trial on an occupied board.

Source revision `f5df44513bce6c091401337696d94e42a12b10ae` on main. This record precedes dedicated ISTA development. It is a manifest and recovery guide. It does not contain a bootable image or redistribute the weights.

## Owner service at intake

On 17 December 2026 the Orin NX 16 GB was awake on [boost72](../jetson/profile.boost72), one 32,768-token slot, MAXN with a 918 MHz ceiling. The attached reference gateway was active. Browser, authenticated editor and both unauthenticated denial checks passed. The running server mapped down72, shortlist, compact and r88. All entries in the [boost72 manifest](../jetson/boost72.sha256) passed, including the preserved r6 router. The live r88 file matched SHA-256 `827610cccec259398b11feb38ae3eb925ca2a3e66e4b0a55819273a5baa33ea6`.

- [Original IQ1_M, IQ4_NL lookup table and Q8 DFlash2 hashes](../snapshots/2026-12-12-boost/weights.sha256) · [llama.cpp revision](../snapshots/2026-12-12-boost/upstream) · [GGUF metadata](../portability/baseline.json).
- [Launcher](../jetson/qwen4) · [gateway restoration](../ga1a_os/AUTOSTART.md) · [r88 live typing](../jetson/prefix88/README.md). Keep the deployed manifest, contract template, keep-loaded policy, separate engine copy, startup units, networking and power settings intact.
- The [historical snapshot](../snapshots/2026-12-12-boost/README.md) predates boost72. Never substitute it for the live manifest.

## Isolated candidate

[ISTA IQ2_S with BF16 n-gram table](../jetson/ista96/weights.sha256) remains on the Jetson under `~/qwen4/ista96`. [Header inventory](../results/2026-12-17/lab-96/inventory.json) · [runtime pins](../jetson/ista96/bundle.py) · [schedule and settings](../jetson/ista96/trial.py) · [guarded launcher](../jetson/ista96/run). Use the original Round 96 directory only for reading. Put new bundles and libraries in fresh sibling directories. Keep the production port 8094 and lab port 18094 separate.

## Recovery checks

Before a test save the active profile, running state, gateway ownership, loaded library hashes and inventory. Verify the target hashes and the live service again. Check for clients, jobs, pending work, a busy slot and an occupied experiment lock. Defer if occupied. Stop only a previously active idle attached gateway and idle model. Run detached with the one-second guard, a cleanup trap and exclusive lock, following [AGENTS.md](../AGENTS.md#run-jetson-experiments-safely).

On every exit stop only the trial process group. Compare the saved profile and manifests. Restart the original model if previously running with descriptor 9 closed, verify loopback health and release the lock. Restore only the gateway that was running before the test. Check SSH, process maps, one original slot, owner status and smoke checks, lock availability and closed trial port. Gateway credentials rotate. Stop on a restoration failure and investigate before another trial. Keep private details and raw logs off Git.

## Recheck offline

Run `python3 -B -m ista.check` in the source checkout. It compares the tracked manifests, launcher, guard, Round 96 code, original measurements and inventory against the intake commit, then rechecks the public accounting, edit hashes and speed budget. This check needs Git history. It does not check the remote service or rescore private answers.

The [layer map](layers.csv) comes from the first shard at the pinned revision. Add `--target PATH` to compare the full header inventory and reconstruct the map locally. A matching header only confirms metadata. Verify both complete file hashes on the Jetson before inference. Blocks 0–39 are active decoder blocks. Exclude the Q4_K extension block 40 from the depth-four DFlash2 count. Gate and up share a format within each active block. Check fusion and strides during execution separately.
