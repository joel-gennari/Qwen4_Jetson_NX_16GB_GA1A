"""Use the frozen expert selection rules, checking the operator label first."""
import json
from pathlib import Path
import sys
from bundle import MODES
from ista100 import report as previous
from jetson.ista99.report import guard


def report(root):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Failed replay')
    raw = (root/'probe.txt').read_text()
    if 'xs_glu' in raw or MODES != previous.MODES:
        raise ValueError('Wrong control')
    times = previous.score(raw.replace('iq1s_glu','xs_glu'))
    mode = previous.select(times)
    return dict(comparisons=20480*len(MODES)*8, mode=mode, settings=MODES[mode-1] if mode else None,
                telemetry={k:guard(root/f'{k}.csv') for k in ('build','probe')},
                median_ns={f'{s}_{ids}':v for (s,ids),v in times.items()})


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
