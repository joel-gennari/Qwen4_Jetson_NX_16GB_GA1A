# Optional IQ1_M CUDA backend

This experiment changes the small-batch quantized matrix-vector kernel only. The pinned llama.cpp revision is `1f48d0c2dfbd2677bfd728649b71ef49e93afa80`. The Unsloth IQ1_M file on this machine has 16 IQ1_M matrices among 120 routed expert matrices in its main layers. Other quantizations retain the original dispatch.

## Why it can be exact

For an eight-element IQ1_M group the effective coefficient is a grid value minus one, offset by ±1/8. Multiplying by eight gives a signed integer in [−9, 9]. A 4,096-entry table includes the shift bit in the index and stores the eight signed coefficients as two packed words. This replaces the two activation sums and floating-point adjustment per group with a scaled integer dot product. The largest absolute value before the final scale is bounded by 32 × 9 × 128 × 15 = 552,960, within exact integer representation in float32. The table grows from 8 KiB to 32 KiB, so the net speed effect requires measurement.

## Build on the Jetson

Place these files in `$HOME/qwen4/dot-experiment` alongside the existing `../llama.cpp/build`. Use a fresh directory name for each run. The script queries the existing Ninja instructions, compiles a private copy of `mmvq.cu`, and links it with the other original objects. All build outputs are local to the named directory.

```sh
cd ~/qwen4/dot-experiment
export PATH="${QWEN4_VENV:-$HOME/qwen4/.venv}/bin:/usr/local/cuda/bin:$PATH"
export LD_LIBRARY_PATH="/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
nice -n 18 ${QWEN4_VENV:-$HOME/qwen4/.venv}/bin/python -B build.py build r1
${QWEN4_VENV:-$HOME/qwen4/.venv}/bin/python -B build.py verify r1
```

The second command compares 131,072 device dot products against the original implementation. The deterministic seed exercises all 4,096 grid/shift combinations at each lane, signed extrema, zeros and random inputs. Only a bitwise pass creates the `libggml-cuda.so.1` symlink. Save `qualification.txt` with any downstream timing. This is a kernel check. It does not establish end-to-end model parity or speed.

For an isolated benchmark, prepend the absolute verified directory to `LD_LIBRARY_PATH` for that process only and check `/proc/<pid>/maps` for `candidate.so`. Remove that directory from the process environment to use the original backend. No server starts during either build or verification.

## 2026-12-12 qualification

At 14:01:06 UTC+11 the [r1 device test](qualification-r1.txt) returned zero mismatches and zero nonfinite values across 131,072 comparisons. The SM87 backend resolved through `ldd` on the existing server. A separate CPU comparison covered all 32,768 signed table bytes. The generated CUDA source and table were byte-identical on regeneration. Inference timing is separate.
