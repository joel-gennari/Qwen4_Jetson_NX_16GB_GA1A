# Glimmer IQ2_S intake · 22 December 2026

The [publisher's release](https://huggingface.co/ISTA-DASLab/Muse-Glimmer-1.5-30B-GSQ-RCO-GGUF/tree/50d3ef7c9a9df569ab7ada95cb9bd816bb9279e1) supplies the expected file length and LFS SHA-256. The [inventory](iq2_s.json) pins these alongside independent header fingerprints and the [llama.cpp candidate](https://github.com/ggml-org/llama.cpp/tree/cbaade73f34790b5c1df0127cb878bc1bc81e974). The source digest identifies the downloaded GitHub tarball. It does not establish build or CUDA compatibility.

## Reference board

At intake, `ga1a doctor` reported GA1A OS 1.13.0, ISTA resident with 65,536 context, gateway ready and 1,603 MiB available out of 15,642 MiB. The original Qwen4 process was stopped. SSD space was about 940 GiB free. The board reported aarch64 and CUDA toolkit 12.6.68. CMake 3.31.6 is available through the standalone executable in `~/qwen4/tools/cmake/data/bin`. The shell wrapper alone could not import its Python module.

The separate private staging directory contains the following files.

| Under `~/glimmer/` | Purpose |
| --- | --- |
| `weights/Muse-Glimmer-1.5-30B-GSQ-RCO-IQ2_S.gguf` | Unmodified text model, 11,805,729,024 bytes |
| `source/llama.tar.gz` | Unbuilt upstream source from the pinned commit |
| `intake/glimmer/` | Read-only checker and inventory |
| `intake/portability/inventory.py` | Existing standard-library GGUF reader |

The model and archive were downloaded to new private files, checked with SHA-256 and renamed only on success. No draft, vision projector, compiled binary or model service is included. A future cleanup should remove only these staged copies after checking for later work.

**Verified 22 December.** The full on-device check matched both digests and the independently captured GGUF inventory. The final status check showed the same ISTA process, 65,536 context, a ready authenticated gateway and 1,598 MiB available.

## Recheck

Run from the source checkout for the offline tests and capacity estimates.

```sh
python3 -B -m unittest discover -s glimmer
python3 -B -m unittest discover -s portability
python3 -B -m glimmer.check
```

To verify the staged copy, run these commands from the workstation. The middle command reads the full GGUF at low priority and compares the archive, weights, metadata, template, tokenizer and layout with the pins. A partial file or mismatch fails the check. It never imports llama.cpp or starts a model.

```sh
ga1a doctor
ssh jetson 'cd ~/glimmer/intake && ionice -c3 nice -n 15 python3 -B -m glimmer.check --stage ..'
ssh jetson 'cd ~/.local/share/ga1a-ista/current && python3 -IB ga1a_os/ista_resident.py status'
```

## What the header establishes

The first 16 MiB supplied a complete GGUF v3 header. It identifies `muse-glimmer`, 731 tensors, 52 blocks, a 202,048-token vocabulary and 1,048,576 trained context. Type 42 occurs 16 times and maps to Q2_0 in the [pinned GGML types](https://github.com/ggml-org/llama.cpp/blob/cbaade73f34790b5c1df0127cb878bc1bc81e974/ggml/include/ggml.h). Validate all mixed tensor types before timing.

The BF16 input table has 6,656 × 202,048 elements, or 2,689,662,976 bytes. The remaining file is about 9.12 GB. Both GPU weights and touched CPU pages consume shared memory. File size alone cannot establish the working set.

The attention pattern repeats three 2,048-token sliding layers and one global layer. Two KV heads each store 128 key and 128 value elements. At FP16 that is 1,024 bytes per retained position per layer. For context C, the ideal payload is `1024 × (13 × C + 39 × min(C, 2048))` bytes.

| Single slot | Ideal FP16 KV payload | FP16 if every layer retains full context |
| --- | ---: | ---: |
| 8K | 182 MiB | 416 MiB |
| 16K | 286 MiB | 832 MiB |
| 32K | 494 MiB | 1,664 MiB |
| 64K | 910 MiB | 3,328 MiB |

These calculations exclude alignment, cache padding, extra batch positions, scratch space, CUDA allocations and the OS. Verify actual allocations before increasing context. No Glimmer speed, quality or fit result is available yet.
