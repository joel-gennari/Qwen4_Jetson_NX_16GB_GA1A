# Round 71 · IQ2 expert down projections

Hypothesis — staging Q8_1 activations once per block can reduce the strided loads repeated across rows. Compare 40 routed assignments over five positions and eight routes, 512 input and 2,048 output elements. Select the serving kernel from the pinned group15 header as the control, including its route planner for XS. Keep the paired half-warp arithmetic and reduction order. Test aligned weight decoding with optional activation and selector staging. XXS always uses staged selectors with the original group15 decoder.

The [eight candidate configurations](score.py) use four, eight or sixteen warps, one or two pairs of rows per warp, with and without shared staging. The existing down14 planner chooses disjoint assignment pairs per launch. A follower exits before the shared barrier. Collect all timings including planning during CUDA graph replay.

Use the [down14 inputs](../down14/probe.inc) with new seeds 71023 and 71097. Require bit-identical finite outputs across all three types, skipped slots, repeated IDs, padded strides and dense inputs. Compare 24 distinct experts from the mixed layout and 40 distinct experts. Rotate order over nine warmups and 24 measured rounds of eight launches per mode. Reverse the rotation within each round on seed two.

On seed one choose the fastest median at 24 among modes saving at least 10% with no regression at 40. Require both criteria again on seed two for that mode. Keep the control for any format that misses. For a combined backend require at least 10% lower total mixed cost on both seeds weighted by the [actual layer counts](../../portability/baseline.json) of 24 XS, eight XXS and eight S layers. A kernel pass permits an isolated comparison only.

Run local tests with `python3 -B -m unittest discover -s dot-experiment/down71`. Send this folder to a fresh directory immediately under dot-experiment on the device. Preserve group15/full, round7/bench, verify12 and down14. Follow the usual [guarded probe procedure](../../jetson/round12/probes). End the process to roll back. Check SSH, idle serving state, hashes and telemetry. No system, service or model configuration changes.
