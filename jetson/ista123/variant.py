HEADERS = ('packed.cuh','tile.cuh','iq3.cuh','gate100.cuh','gate102.cuh','gate105.cuh','dense106.cuh','dense118.cuh')
RECEIPT = '4ef78f23855538bbfdb9816c7872636bdfad0c42ded772db42572f7c64fd73b7'
COMMANDS = '7f054bebd12d6dc94c284df3d33353555fc70138e41fd0db1cabbec0b4a5d427'
TIMINGS = '21473133c6d6fd98a506186912b014ccbd075c0566d3b351c58c7003a6c4742a'
GATE = TILE = '81cade8f1c28ed6bdfe8945cdc9f89e44415c47d0257c5875f38dcf0c0ec6529'
NAME = 'down121'
MODE = 3
SPEC = (4,1,0,8)
DOWNS = (['iq3s mode=7'], ['iq3s mode=7', f'iq3xxs mode={MODE}'])


def dispatch(source):
    include = '#include "dense118.cuh"'
    start = source.index('    if (ids_d && src0->type == GGML_TYPE_IQ3_S &&')
    end = source.index('    if (ids_d && src0->type == GGML_TYPE_IQ2_XS &&', start)
    old = source[start:end]
    call = 'down98<GGML_TYPE_IQ3_S,4,1,1,8><<<dim3(32,40),dim3(32,4)'
    if (source.count(include) != 1 or NAME in source or old.count(call) != 1 or
            old.count('GGML_TYPE_IQ3_S') != 2 or old.count('ISTA_DOWN98 iq3s mode=7') != 1):
        raise ValueError('Unexpected CUDA source')
    spec = ','.join(map(str,SPEC))
    grid = 1024//(SPEC[0]*SPEC[-1])
    new = old.replace(call, f'{NAME}<GGML_TYPE_IQ3_S,{spec}><<<dim3({grid},40),dim3(32,{SPEC[0]})')
    new = new.replace('GGML_TYPE_IQ3_S','GGML_TYPE_IQ3_XXS').replace('first98','first121')
    new = new.replace('ISTA_DOWN98 iq3s mode=7',f'ISTA_DOWN98 iq3xxs mode={MODE}')
    return (source[:start]+new+source[start:]).replace(include,include+f'\n#include "{NAME}.cuh"')
