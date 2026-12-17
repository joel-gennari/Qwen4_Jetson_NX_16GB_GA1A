"""Use the winning standalone mode and preserve the preceding private CUDA path."""
from pathlib import Path
import sys
import tempfile

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista99.link import checked
from jetson.ista101 import bundle as prior, link
from jetson.ista103 import variant

CONTROL = 'ista101'
GATES = (prior.GATES[1], prior.GATES[1]+[f'IQ3_S mode={variant.MODE}'])
HERE = Path(__file__).resolve().parent


def generate():
    source = checked(Path(link.__file__), '58d3ef91bb0ba009dd54d3c7740353c2ba644563489694e34ee7b408a9fe642b')
    constants = Path(variant.__file__).read_text()
    source = (source[:source.index('BASE = ')] + "BASE = ROOT/'ista101/full'\nPROBE = ROOT/'ista102'\n"
              + constants + source[source.index('\n\ndef dispatch('):])
    source = replace(source, 'if not tile.endswith(header):', '''checked(PROBE/'bench/decode98.cuh',DECODER)
    if checked(PROBE/'bench/gate102.cuh',GATE) != header:''')
    return source


def build(out):
    sys.path.insert(0,str(HERE.parents[1]/'dot-experiment'))
    from ista102.bundle import gate, MODES
    if not 1 <= variant.MODE <= len(MODES) or MODES[variant.MODE-1] != variant.SPEC:
        raise ValueError('Unexpected IQ3_S gate settings')
    with tempfile.TemporaryDirectory() as d:
        header = Path(d)/'gate102.cuh'
        header.write_text(gate())
        checked(header,variant.GATE)
        prior.build(out, CONTROL, GATES, variant, header)
    (out/'link.py').write_text(generate())
    (out/'inputs.sha256').write_text(manifest(out, [p.name for p in out.iterdir() if p.name != 'inputs.sha256']))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
