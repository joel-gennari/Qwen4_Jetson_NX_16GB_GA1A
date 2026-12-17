"""Qualify the two remaining generic down projections on the native five-position fixture."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from ista98 import bundle as prior
from verify12.build import once

MODES = prior.MODES


def tile():
    body = prior.tile()
    body = body[body.index('// One CTA'):]
    body = once(body,'local ? 512','local ? 256').replace('iq3s_grid','iq3xxs_grid')
    return (HERE/'decode.cuh').read_text()+'\n'+body.replace('down98','down121').replace('decode98','decode121')


def bundle(out):
    prior.bundle(out)
    src = once(prior.fixture(),'98041 : 98017','121041 : 121017')
    src = once(src,'GGML_TYPE_IQ3_S,block_iq3_s>("iq3s"', 'GGML_TYPE_IQ3_XXS,block_iq3_xxs>("iq3xxs"')
    (out/'fixture.inc').write_text(src.replace('down98<','down121<'))
    (out/'tile.cuh').write_text(tile())
    (out/'inputs.sha256').write_text(prior.manifest(out,[p.name for p in out.iterdir() if p.name!='inputs.sha256']))


if __name__=='__main__':
    bundle(Path(sys.argv[1]))
