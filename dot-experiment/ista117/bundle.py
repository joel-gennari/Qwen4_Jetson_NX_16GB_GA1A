"""Isolated native/candidate graph replay, three dense IQ4_XS geometries."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ista98 import bundle as prior
from verify12.build import checked, once

# Inputs, outputs, calls per full five-position pass.
SHAPES = ((2048, 12288, 18), (2048, 8192, 6), (4096, 2048, 12))
MODES = ((4, 3, 0, 0), (4, 5, 0, 0), (8, 2, 0, 0), (4, 3, 0, 1),
         (4, 5, 0, 1), (8, 2, 0, 1), (4, 3, 1, 1), (8, 2, 1, 1))
MATRICES = 4


def fixture(modes=MODES, number=117):
    src = checked(HERE.parent/'ista106/fixture.inc',
                  '3cba7395d3f32fec4c7eba5218f4decb55d57e03ebd0eadae681922eb5b9387e')
    src = src[:src.index('int main()')].replace('106', '117')
    src = src.replace('Q8_0','IQ4_XS').replace('block_q8_0','block_iq4_xs')
    src = once(src,'QI8_0 == 8 && VDR_IQ4_XS_Q8_1_MMVQ == 2','QI4_XS == 32 && VDR_IQ4_XS_Q8_1_MMVQ == 4')
    src = once(src,'rows117 = 8192, matrices117 = 16',f'matrices117 = {MATRICES}')
    src = once(src, 'static void trial117', 'template<int K, int rows117> static void trial117')
    src = once(src, 'dim3(4096,1,1)', 'dim3(rows117/2,1,1)')
    src = once(src, 'out,256,', 'out,K,')
    src = src.replace('k < 8;', 'k < K/256;', 1).replace('k < 8;', 'k < K/32;', 1)
    src = once(src, 'for (auto & q : w.qs) {', '''w.scales_h = row == 4 || row == 5 ? 0xaaaa : rng();
                for (auto & s : w.scales_l) s = row == 4 || row == 5 ? 0 : rng();
                for (auto & q : w.qs) {''')
    src = src.replace('q = int(rng() & 255)-128;', 'q = rng() & 255;', 1)
    lines = []
    for i, mode in enumerate(modes,1):
        w = mode[0]
        rows_per_block = {117:w, 118:w*mode[2], 119:16}[number]
        spec = ','.join(map(str,mode))
        lines.append(f'            if (mode == {i}) dense117<K,{spec}><<<dim3(rows117/{rows_per_block}),dim3(32,{w}),0,stream>>>(w,a,out,sx,sy,sd);')
    src = once(once(src, '@MODES@', str(len(modes)+1)), '@LAUNCHES@', '\n'.join(lines))
    src += 'int main() {\n'
    for k, rows, _ in SHAPES:
        src += f'    std::puts("shape {k} {rows}");\n    for (int pass=0; pass<2; ++pass) {{\n'
        for layout, padding in enumerate((1, 0, 3)):
            src += (f'        trial117<{k},{rows}>(pass,{layout},{k//256+padding},'
                    f'{k//32+padding},{rows+padding});\n')
        src += '    }\n'
    return src.replace('117', str(number)) + '    std::puts("complete");\n}\n'


def bundle(out):
    prior.bundle(out)
    (out/'fixture.inc').write_text(fixture())
    (out/'tile.cuh').write_bytes((HERE/'dense117.cuh').read_bytes())
    files = [p.name for p in out.iterdir() if p.name != 'inputs.sha256']
    (out/'inputs.sha256').write_text(prior.manifest(out, files))


if __name__ == '__main__':
    bundle(Path(sys.argv[1]))
