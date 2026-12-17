HEADERS = ('packed.cuh','tile.cuh','iq3.cuh','gate100.cuh','gate102.cuh','gate105.cuh')
RECEIPT = '3c2ee57c98fe94d2d6308bcab034fb6fe6d698694f7a573fa68d5fcf8b975ce4'
COMMANDS = '559e912d59235a3458442ef5f273032d5f449fed37e393d2c05e1dbbe4eccb3e'
TIMINGS = 'f4984446befc9805248b288a2e4b6f2c7cba71f6bc2528c416e5877534122d37'
GATE = TILE = '17effe3f089a46aa0719cf8c8776ca2c54985a246d8cca77777fb70451b64321'
NAME = 'dense106'
MODE = 9
SPEC = (4,4,4,1,0)
MARKERS = ([], [f'Q8_0 mode={MODE}'])


def dispatch(source):
    anchor = '    const mmvq_parameter_table_id table_id  = get_device_table_id(cc);'
    include = '#include "gate105.cuh"'
    if source.count(anchor) != 1 or source.count(include) != 1 or NAME in source:
        raise ValueError('Unexpected CUDA source')
    spec = ','.join(map(str,SPEC))
    warps, _, tile, _, _ = SPEC
    call = f"""
    if constexpr (type == GGML_TYPE_Q8_0) {{
        if (cc == 870 && warp_size == 32 && !ids &&
                !fusion.shared_up && !fusion.shared_gate && !fusion.shared_dst &&
                !fusion.gate && !fusion.x_bias && !fusion.gate_bias &&
                !fusion.x_scale && !fusion.gate_scale &&
                ncols_x == 256 && nrows_x == 8192 && ncols_dst == 5 &&
                stride_row_x == 8 && stride_col_y == 16 && stride_col_dst == 8192 &&
                nchannels_x == 1 && nchannels_y == 1 && nchannels_dst == 1 &&
                nsamples_x == 1 && nsamples_dst == 1 &&
                ((reinterpret_cast<uintptr_t>(vx) | reinterpret_cast<uintptr_t>(vy) |
                  reinterpret_cast<uintptr_t>(dst)) & 3u) == 0) {{
            static thread_local bool first = true;
            if (first) {{
                std::fprintf(stderr, "ISTA_DENSE Q8_0 mode={MODE}\\n");
                first = false;
            }}
            {NAME}<{spec}><<<dim3({8192//(warps*tile)},1,1),dim3(32,{warps},1),0,stream>>>(
                static_cast<const block_q8_0 *>(vx), static_cast<const block_q8_1 *>(vy),
                dst, stride_row_x, stride_col_y, stride_col_dst);
            CUDA_CHECK(cudaGetLastError());
            return;
        }}
    }}
"""
    return source.replace(anchor,anchor+call).replace(include,include+f'\n#include "{NAME}.cuh"')
