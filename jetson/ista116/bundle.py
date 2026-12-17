"""Isolated dense specialization added to the last qualified ISTA library."""
from pathlib import Path
import sys

from jetson.ista96.bundle import manifest
from jetson.ista97.bundle import replace
from jetson.ista99.link import checked
from jetson.ista101 import bundle as prior, link
from jetson.ista107 import bundle as previous

HERE = Path(__file__).resolve().parent
CONTROL = 'ista107'
GATES = (previous.GATES[1], previous.GATES[1])


def generate(implementation, control, probe):
    template = checked(Path(link.__file__), '58d3ef91bb0ba009dd54d3c7740353c2ba644563489694e34ee7b408a9fe642b')
    source = (template[:template.index('BASE = ')] +
              f"BASE = ROOT/'{control}/full'\nPROBE = ROOT/'{probe}'\n" +
              Path(implementation.__file__).read_text() + template[template.index('\n\ndef link():'):])
    return replace(source, 'if not tile.endswith(header):', 'if tile != header:')


def dense_bundle(out, implementation, control, probe, markers):
    header = HERE.parents[1]/'dot-experiment'/probe/(implementation.NAME + '.cuh')
    checked(header, implementation.TILE)
    prior.build(out, control, GATES, implementation, header)
    (out/'link.py').write_text(generate(implementation, control, probe))
    trial = out/'trial.py'
    src = replace(trial.read_text(), '        record = dict(mode=mode,', f"""        dense = sorted(set(re.findall(r'ISTA_DENSE (\\w+ mode=\\d+)', log.read_text())))
        if dense != ({markers[1]!r} if mode == 'new' else {markers[0]!r}):
            raise ValueError('Wrong dense dispatch')
        record = dict(mode=mode, dense=dense,""")
    trial.write_text(src)
    previous.check_owner(out/'run')
    (out/'inputs.sha256').write_text(manifest(out, [p.name for p in out.iterdir() if p.name != 'inputs.sha256']))


def build(out):
    from jetson.ista116 import variant
    sys.path.insert(0, str(HERE.parents[1]/'dot-experiment'))
    from ista106.bundle import MODES
    if not 1 <= variant.MODE <= len(MODES) or MODES[variant.MODE-1] != variant.SPEC:
        raise ValueError('Unexpected Q8_0 settings')
    dense_bundle(out, variant, CONTROL, 'ista106', variant.MARKERS)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
