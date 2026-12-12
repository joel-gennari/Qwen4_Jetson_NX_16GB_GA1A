# Fused IQ2_XXS gate and up projections

The [T2 trace](../../results/2026-12-12/tune-04/trace/operators.tsv) shows 20.66% of cumulative GPU kernel time in this operation for one short slice of generation. T1 made this part slower. T4 keeps T3's improvements for down projections and tries decoding signs using arithmetic in registers for the fused operator. The pinned GGML type numbers are 16 for IQ2_XXS, 17 for IQ2_XS and 22 for IQ2_S.

## Exact sign expansion

For four values, take a nibble of sign bits. Multiplying it by 0x204081 copies the four bits at shifts 0, 7, 14 and 21. Mask with 0x01010101 to leave one bit at the bottom of each corresponding byte. Multiplying those isolated bits by 255 gives an all-ones mask for each negative byte. XOR the positive magnitude with the mask and add the isolated bits. This negates only selected bytes. Magnitudes are nonzero and below 128 in the pinned codebook, so no carry can affect a neighbouring byte. The remaining integer dot products, scaling and floating-point reductions stay in the same order. The high sign bit still follows the original parity rule.

[Standalone trials](../../results/2026-12-12/tune-04/up-verify.txt) compare the whole projection at four token positions and eight routes. The expand variant applies both operations above. The add variant only replaces the final packed byte subtraction. Each matched the original dot for all 524,288 synthetic cases and all 98,304 matrix outputs. These results include the non-fused comparison as a control. T4 only changes the fused IQ2_XXS path relative to T3.

## Reproducing the checks

Use the same pinned checkout, build tools and idle device window as the [down projections](README.md). On a fresh installation use the saved [probe wrapper](../../results/2026-12-12/tune-04/probes.sh) from the Jetson project root with build, then verify. Its two directories must not already exist. The [T4 wrapper](../../results/2026-12-12/tune-04/fused.sh) uses build_fused.py with the same stages. The build reuses the original Ninja object list. Verification compiles the parity probe again using the expanded function in the actual T4 header. It then checks all three down projections before publishing the private library symlink. The parent trial harness requires both qualification files and an unused output name.

The wrappers assume the tune-04 output directory exists. Use fresh output names for later work. Neither script changes the system CUDA installation. CPU work, memory bandwidth, draft acceptance and other GPU operations all contribute to reply time.
