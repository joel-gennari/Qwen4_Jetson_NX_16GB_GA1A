#pragma once
#include <cstdint>
#include <cstdio>

// One invocation for a single target layer, never across different layers.
#ifdef __CUDACC__
__host__ __device__
#endif
static inline int distinct13(const int32_t * ids, int64_t stride) {
    if (!ids || stride < 8) return -1;
    uint32_t seen[8] = {};
    int n = 0;
    for (int t = 0; t < 5; ++t) {
        uint32_t token[8] = {};
        for (int r = 0; r < 8; ++r) {
            const int id = ids[t * stride + r];
            if (id < 0 || id >= 256) return -1;
            const int word = id >> 5;
            const uint32_t bit = uint32_t(1) << (id & 31);
            if (token[word] & bit) return -1;
            token[word] |= bit;
            if (!(seen[word] & bit)) ++n;
            seen[word] |= bit;
        }
    }
    return n;
}

#ifdef __CUDACC__
#include <cuda_runtime.h>

// Read actual device memory on every graph launch, never a host-side routing copy.
static __global__ void reuse13_count(const int32_t * ids, int64_t stride, int group, int captured) {
    printf("q4_reuse13 %d %d %d\n", group, captured, distinct13(ids, stride));
}

static cudaError_t reuse13_enqueue(const int32_t * ids, int64_t stride, int group, cudaStream_t stream) {
    cudaStreamCaptureStatus state;
    cudaError_t status = cudaStreamIsCapturing(stream, &state);
    if (status != cudaSuccess) return status;
    const bool captured = state == cudaStreamCaptureStatusActive;
    // This marker runs once on capture. The device line runs on every replay.
    if (captured) std::fprintf(stderr, "q4_reuse13_capture\n");
    reuse13_count<<<1,1,0,stream>>>(ids, stride, group, int(captured));
    return cudaGetLastError();
}
#endif
