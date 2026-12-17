"""Final three IQ1_S fused gate and up pairs on the frozen 40-assignment layouts."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from ista100 import bundle as prior
from verify12.build import checked, once

MODES = prior.MODES


def tile():
    src = checked(prior.HERE/'gate.cuh','4e9657d1216637e5b10386c8aaf5a3c9bce7326c8e0c60a9a8279623b9282249')
    src = once(src,'sizeof(block_iq2_xs) == 74','sizeof(block_iq1_s) == 50')
    src = once(src,'local ? 640','local ? 2048')
    src = once(src,'k < 640','k < 2048')
    src = once(src,'k < 512 ? lut_iq2_xs[k] : flips7[k-512]','iq1s_grid_gpu[k]')
    src = src.replace('swiglu100','swiglu122').replace('gate100(', 'gate122(')
    return (HERE/'decode.cuh').read_text()+'\n'+src.replace('decode71<GGML_TYPE_IQ2_XS,','decode122<GGML_TYPE_IQ1_S,')


def bundle(out):
    prior.down.bundle(out)
    src = prior.fixture(prior.down.fixture())
    src = once(src,'100041 : 100017','122041 : 122017')
    src = once(src,'GGML_TYPE_IQ2_XS,block_iq2_xs>("xs_glu"', 'GGML_TYPE_IQ1_S,block_iq1_s>("iq1s_glu"')
    src = once(src,'        for (auto & q : block.qs) q = int(rng()&255)-128;', '''        int total = 0;
        for (auto & q : block.qs) {
            q = int(rng()&255)-128;
            total += q;
        }
        const float d = __low2float(block.ds);
        block.ds = __halves2half2(__float2half(d), __float2half(d*total));''')
    (out/'fixture.inc').write_text(src.replace('gate100<','gate122<'))
    (out/'tile.cuh').write_text(tile())
    (out/'inputs.sha256').write_text(prior.down.manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__=='__main__':
    bundle(Path(sys.argv[1]))
