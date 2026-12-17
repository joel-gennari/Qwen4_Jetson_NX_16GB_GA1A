HEADERS = ('packed.cuh','tile.cuh','iq3.cuh','gate100.cuh','gate102.cuh','gate105.cuh','dense106.cuh')
RECEIPT = 'dfac63e1de36a1a8b409ece2da5131af9fbf8568bf4640404ad2f1745e5e8d4c'
COMMANDS = 'd312fb2e964c39b8f35be945c74aa711a976b44dd327884b5a84b2a6ce5242e0'
TIMINGS = '3f1a38b2e76443dbf7cc264c309641dc5c629ed22c68db9afcc760f270e40558'
GATE = TILE = '619885407cc7c39b74a1dcdd648e05e522e79a3c7f5487583707d2e7ff0f1de3'
NAME = 'dense118'
MODE = 1
SPEC = (4,4,2,0)
ROWS = SPEC[0]*SPEC[2]
SHAPES = ((2048,12288), (2048,8192), (4096,2048))
MARKERS = (['Q8_0 mode=9'], sorted(['Q8_0 mode=9']+[f'IQ4_XS_{k}_{rows} mode={MODE}' for k,rows in SHAPES]))


def dispatch(source):
    anchor = '    const mmvq_parameter_table_id table_id  = get_device_table_id(cc);'
    include = '#include "dense106.cuh"'
    if source.count(anchor) != 1 or source.count(include) != 1 or NAME in source:
        raise ValueError('Unexpected CUDA source')
    spec = ','.join(map(str,SPEC))
    warps = SPEC[0]
    call = """
    if constexpr (type == GGML_TYPE_IQ4_XS) {
        if (cc == 870 && warp_size == 32 && !ids &&
                !fusion.shared_up && !fusion.shared_gate && !fusion.shared_dst &&
                !fusion.gate && !fusion.x_bias && !fusion.gate_bias &&
                !fusion.x_scale && !fusion.gate_scale && ncols_dst == 5 &&
                nchannels_x == 1 && nchannels_y == 1 && nchannels_dst == 1 &&
                nsamples_x == 1 && nsamples_dst == 1 &&
                !(reinterpret_cast<uintptr_t>(vx) & 7u) &&
                !((reinterpret_cast<uintptr_t>(vy) | reinterpret_cast<uintptr_t>(dst)) & 3u)) {
"""
    for k,rows in SHAPES:
        call += f"""            if (ncols_x == {k} && nrows_x == {rows} &&
                    stride_row_x == {k//256} && stride_col_y == {k//32} && stride_col_dst == {rows}) {{
                static thread_local bool first = true;
                if (first) {{
                    std::fprintf(stderr, "ISTA_DENSE IQ4_XS_{k}_{rows} mode={MODE}\\n");
                    first = false;
                }}
                {NAME}<{k},{spec}><<<dim3({rows//ROWS},1,1),dim3(32,{warps},1),0,stream>>>(
                    static_cast<const block_iq4_xs *>(vx), static_cast<const block_q8_1 *>(vy),
                    dst, stride_row_x, stride_col_y, stride_col_dst);
                CUDA_CHECK(cudaGetLastError());
                return;
            }}
"""
    call += "        }\n    }\n"
    return source.replace(anchor,anchor+call).replace(include,include+f'\n#include "{NAME}.cuh"')
