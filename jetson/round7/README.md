# Draft-length experiment

[adapt.py](adapt.py) builds an isolated copy of the pinned common library with the existing compact sampler object. [depth.hpp](depth.hpp) holds one small counter per single-slot DFlash2 implementation and resets at request start. Only the isolated test uses this override. The private copy of speculative.cpp chooses the number of masks before the draft computation. The original target still verifies the tokens. No weights, GPU clocks or upstream sources change.

With a configured maximum of four, a greedy single-slot coding request starts with three masks. Over the last non-overlapping eight verification rounds it enters four at 21/24 accepted and returns to three at 22/32 or lower. If four masks are not configured, sampling is probabilistic or the prompt-lookup path receives a token history, the original maximum applies. While editing, the prompt-lookup method can still propose longer spans. Counters log only depth at the start of each window. They do not record tokens. The [boundary checks](test_depth.cpp) cover both switch points, inactive feedback and sequence reset.

See the [round protocol](../../ROUND7.md) for the workload, guard and decision. The [capacity note](CAPACITY.md) covers the separate larger-window trials.
