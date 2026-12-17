HEADERS = ('packed.cuh','tile.cuh','iq3.cuh','gate100.cuh','gate102.cuh','gate105.cuh','dense106.cuh','dense118.cuh','down121.cuh')
TIMINGS = 'f55b5b12076d6d19f26185369e16dd9f0d19f4972e67c088714f673f016ce1db'
GATE = TILE = '9706f316a56275e436670d43e20f8a94e4232c7feead5fe1ebb4cda730b86194'
NAME = 'gate122'
MODE = 7
SPEC = (4,6,2,1,1,4)
DOWNS = (['iq3s mode=7','iq3xxs mode=3'], ['iq3s mode=7','iq3xxs mode=3'])


def dispatch(source):
    include = '#include "down121.cuh"'
    guard = '    if (ids_d && fusion && fusion->gate && fusion_local.gate && src0->type == GGML_TYPE_'
    start = source.index(guard+'IQ2_S &&')
    end = source.index(guard+'IQ2_XXS &&',start)
    old = source[start:end]
    call = 'gate105<'+','.join(map(str,SPEC))+'><<<dim3(16,40),dim3(32,4)'
    if (source.count(include) != 1 or NAME in source or old.count(call) != 1 or
            old.count('GGML_TYPE_IQ2_S') != 2 or old.count('ISTA_GATE IQ2_S mode=7') != 1):
        raise ValueError('Unexpected CUDA source')
    new = old.replace('GGML_TYPE_IQ2_S','GGML_TYPE_IQ1_S').replace('gate105<',NAME+'<')
    new = new.replace('ISTA_GATE IQ2_S mode=7',f'ISTA_GATE IQ1_S mode={MODE}')
    return (source[:start]+new+source[start:]).replace(include,include+f'\n#include "{NAME}.cuh"')


RECEIPT = 'b2e9269619b8dd0cb77968a1dfb2f314a52d80e2ceef79f38137637a826e28cc'
COMMANDS = 'a6ec33c191579eb097a19c201d4f5e109016269be75635a12eed6e0fc32c693f'
