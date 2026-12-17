"""Extend only the five-position expert paths in the private dense winner."""
from pathlib import Path
import sys

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista99.link import checked
from jetson.ista101 import bundle as prior
from jetson.ista107.bundle import check_owner
from jetson.ista116.bundle import generate
from jetson.ista120 import variant as dense
from jetson.ista116.bundle import GATES

HERE = Path(__file__).resolve().parent
CONTROL = 'ista120'
MARKERS = (dense.MARKERS[1], dense.MARKERS[1])


def expert(out, config, probe, control, gates, downs):
    from importlib import import_module
    from tempfile import TemporaryDirectory
    sys.path.insert(0,str(HERE.parents[1]/'dot-experiment'))
    kernel = import_module(probe+'.bundle')
    if not 1 <= config.MODE <= len(kernel.MODES) or kernel.MODES[config.MODE-1] != config.SPEC:
        raise ValueError('Changed expert mode')
    with TemporaryDirectory() as d:
        header = Path(d)/(config.NAME+'.cuh')
        header.write_text(kernel.tile())
        checked(header, config.TILE)
        prior.build(out,control,gates,config,header)
    (out/'link.py').write_text(generate(config,control,probe))
    trial = out/'trial.py'
    src = replace(trial.read_text(), "if extra != ['iq3s mode=7']:",
                  f"if extra != ({downs[1]!r} if mode == 'new' else {downs[0]!r}):")
    src = replace(src, '        record = dict(mode=mode,', f"""        dense = sorted(set(re.findall(r'ISTA_DENSE (\\w+ mode=\\d+)', log.read_text())))
        if dense != {MARKERS[0]!r}:
            raise ValueError('Dense dispatch changed')
        record = dict(mode=mode, dense=dense,""")
    trial.write_text(src)
    check_owner(out/'run')
    (out/'inputs.sha256').write_text(manifest(out, [p.name for p in out.iterdir() if p.name!='inputs.sha256']))


def build(out):
    from jetson.ista123 import variant
    expert(out, variant, 'ista121', CONTROL, GATES, variant.DOWNS)


if __name__=='__main__':
    build(Path(sys.argv[1]))
