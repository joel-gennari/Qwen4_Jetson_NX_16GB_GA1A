# Round 106 · ISTA dense Q8_0 projection

**Hypothesis** — In the [Round 104 dense trace](../../results/2026-12-17/lab-104/trace/dense.json) one five-position Q8_0 projection accounted for 80 calls and 11.091 ms per pass over 20 passes. The trace lacked some expert reductions, so use this evidence for the dense shape only. The native kernel assigns two warps to a pair of rows. With just eight 32-value blocks and four lanes per block, the second warp has no dot products. Test whether giving each warp its own rows can save the shared reduction and reuse five Q8_1 inputs.

**Control** — The pinned SM87 `mul_mat_vec_q<GGML_TYPE_Q8_0,5,false,false,false>` has a 4,096 × 1 × 1 grid and 32 × 2 × 1 block. Use 256 inputs, 8,192 outputs and five positions, no expert IDs or fusion, one channel and one sample. Weight, activation and output strides are 8 Q8_0 blocks, 16 Q8_1 blocks and 8,192 floats. Each replay walks 16 independent synthetic matrices with distinct inputs and outputs, rotating through 34 MiB of weights on the measured layout. No weights or prompts from the model are needed.

**Candidates** — [Eleven settings](bundle.py) vary warps per block, minimum resident blocks, rows per warp, aligned weight loads and staged activations, in that order. Each warp handles one, two or four rows. Aligned loads treat each pair of 34-byte weight blocks as 17 words. Two modes stage all 360 activation words in shared memory per block. Every mode preserves two signed dp4a operations per lane, the native scale product, a positive-zero addition and the native reduction tree and destination lane for each row parity.

## Qualification and rollback

- Replay seeds 106017 and 106041 on compact `(8,8,8192)`, observed `(8,16,8192)` and padded `(10,19,8203)` layouts. Each seed reuses the same live values across layouts. Require 43,253,760 finite bit-identical results against native across all modes, including 31,680 zero cases. Require all 57,984 output guard cells to remain untouched and verify the inputs byte for byte.
- Time the measured layout only. Warm up for 12 rounds, rotate through the variants and reverse the order for the second seed. Report median nanoseconds per projection from 24 CUDA event measurements per mode and seed, each spanning all 16 matrices. Select the fastest candidate on seed one. Require that same mode to reduce the median by at least 10% on both seeds. Mode zero retains native. A passing mode still needs a separate paired model trial.
- Follow the [device procedure](../../AGENTS.md#run-jetson-experiments-safely) on the idle reference only. Preserve active editor and gateway requests. The [Round 98 launcher](../ista98/bundle.py) checks the owner model, gateway and lock, monitors compilation and replay, and restores the original services. Stop at 75 °C or below 1,200 MiB available. Independently check SSH, manifests, lock, trial port, idle slot, boost72, r88 maps and gateway after exit. Discard any failed trial and leave the accepted engine unchanged.

## Offline checks and replay

From the checkout root use the [Round 100 private input layout](../ista100/README.md#offline-checks).

```sh
python3 -B -m unittest discover -s dot-experiment/ista106
python3 -B dot-experiment/ista106/check.py "$private"
python3 -B dot-experiment/ista106/bundle.py "$scratch/run106"
```

The host simulator compares each lane's arithmetic before reduction with scalar eight-byte products on the first two and last blocks across all modes and layouts. The checks also cover row ownership, native source identity, the recorded launch geometry, guarded launcher, manifest, timing order, rejection and second-seed confirmation. CUDA compilation, warp reductions, full output parity and performance require a device replay.

| Generated file | SHA-256 |
| --- | --- |
| probe.cu | `5aa5165b61f199bfc6281c0bff21c4722a3bdd5bdfb16136e40f0026ea7e32a9` |
| tile.cuh | `17effe3f089a46aa0719cf8c8776ca2c54985a246d8cca77777fb70451b64321` |
| inputs.sha256 | `f9637f743b52e655ebef1fd0b9f1ad50f2209aa55d0ac9f0d575028bbe34cbd8` |

After preflight, transfer only the bundle to a fresh owner-only directory directly under the runtime. From the runtime root launch `nohup bash run106/run probe >run106/probe-launch.log 2>&1 </dev/null &`. Check the hashes, compiler diagnostics and spills privately, require empty probe stderr, and verify successful exit and recovery. Copy only probe.txt, build.csv, probe.csv and exit into a fresh evidence folder. Score locally with `python3 -B dot-experiment/ista106/report.py "$results"`.

## Integration boundary

The probe stages [dense106.cuh](dense106.cuh) under the inherited name tile.cuh. Keep the original name dense106.cuh for isolated model integration alongside the existing down header. Include after the native vector-dot helpers. Dispatch only for SM87 with 32-lane warps, four-byte aligned buffers and the exact measured shape, strides, types, grid, channel and sample counts above. Require no fusion or IDs. Retain native fallback for every mismatch.

```cpp
dense106<warps,resident,tile,aligned,stage>
    <<<dim3(8192/(warps*tile),1,1),dim3(32,warps,1),0,stream>>>(x,y,dst,8,16,8192);
```

## 17 December 2026 · Paused before the device run

The owner requested a switch to quality after the running gate/up experiment. The local suite and pinned-input generation passed. No CUDA build, GPU parity, timing or model integration was attempted for this shape. Resume with a guarded standalone replay only if speed work resumes.

## 17 December 2026 · Resumed after the harness trials

[Two-seed device replay](../../results/2026-12-17/lab-106/probe/summary.json) passed 43,253,760 bit comparisons, 31,680 zero cases, 57,984 guard cells and immutable inputs. Mode 9 used four warps, four resident blocks, four rows per warp, aligned reads and no activation staging. Native medians of 134.535 and 134.526 µs fell to 58.474 and 58.495 µs. Both savings exceeded 56%. No reported spills or probe errors. Minimum available 12,645 MiB, peak 46.625 °C. The awake original owner, lock, mappings and gateway were verified on recovery. Proceed to [Round 116](../../jetson/ista116/README.md) in isolation.
