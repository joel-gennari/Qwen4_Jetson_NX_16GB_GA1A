"""Separate the last gate change from the down-projection comparison."""
from pathlib import Path
import sys

from jetson.ista123 import bundle as previous, variant as down
from jetson.ista124 import variant

CONTROL = 'ista123'
GATES = (previous.GATES[1], sorted(previous.GATES[1]+[f'IQ1_S mode={variant.MODE}']))
MARKERS = previous.MARKERS


def build(out):
    if variant.DOWNS != (down.DOWNS[1],down.DOWNS[1]):
        raise ValueError('Changed down dispatch')
    previous.expert(out,variant,'ista122',CONTROL,GATES,variant.DOWNS)


if __name__=='__main__':
    build(Path(sys.argv[1]))
