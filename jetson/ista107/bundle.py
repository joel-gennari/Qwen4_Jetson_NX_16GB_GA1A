"""Use the winning standalone mode and preserve the preceding private CUDA path."""
from pathlib import Path
import sys
import tempfile

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista99.link import checked
from jetson.ista101 import bundle as prior, link
from jetson.ista103 import bundle as previous
from jetson.ista107 import variant

CONTROL = 'ista103'
GATES = (previous.GATES[1], sorted(previous.GATES[1]+[f'IQ2_S mode={variant.MODE}']))
HERE = Path(__file__).resolve().parent


def generate():
    source = checked(Path(link.__file__), '58d3ef91bb0ba009dd54d3c7740353c2ba644563489694e34ee7b408a9fe642b')
    constants = Path(variant.__file__).read_text()
    source = (source[:source.index('BASE = ')] + "BASE = ROOT/'ista103/full'\nPROBE = ROOT/'ista105'\n"
              + constants + source[source.index('\n\ndef dispatch('):])
    source = replace(source, 'if not tile.endswith(header):', '''checked(PROBE/'bench/decode71.cuh',DECODER)
    if checked(PROBE/'bench/gate105.cuh',GATE) != header:''')
    return source


def check_owner(run):
    shell = run.read_text()
    # A live session can start while the 6 files are being hashed. Check
    # before spending shared I/O bandwidth and again under lock at cutover.
    start = shell.index('idle() {')
    end = shell.index('restore() {',start)
    functions, check = shell[start:end].split('\nidle\n')
    preflight = functions + '\nowner_idle() {\nidle\n' + check + '}\n'
    shell = shell[:start] + 'owner_idle\n' + shell[end:]
    shell = replace(shell, 'identity > "$out/identity"',
                    'release=$HOME/.local/share/ga1a-os/current\n' + preflight
                    + 'owner_idle\nidentity > "$out/identity"')
    run.write_text(shell)


def build(out):
    sys.path.insert(0,str(HERE.parents[1]/'dot-experiment'))
    from ista105.bundle import gate, MODES
    if not 1 <= variant.MODE <= len(MODES) or MODES[variant.MODE-1] != variant.SPEC:
        raise ValueError('Unexpected IQ2_S gate settings')
    with tempfile.TemporaryDirectory() as d:
        header = Path(d)/'gate105.cuh'
        header.write_text(gate())
        checked(header,variant.GATE)
        prior.build(out, CONTROL, GATES, variant, header)
    (out/'link.py').write_text(generate())
    check_owner(out/'run')
    (out/'inputs.sha256').write_text(manifest(out, [p.name for p in out.iterdir() if p.name != 'inputs.sha256']))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
