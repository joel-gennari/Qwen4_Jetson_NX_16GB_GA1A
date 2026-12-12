"""Freeze an enriched subset of the Round 25 Off bank."""
import json

from quality.direct25.cases import fresh

NAMES = ('unique_frames', 'plateau', 'drift', 'stoppage', 'reserve', 'top_band', 'empty_bins', 'fleet')


def requests():
    off = {name: data for name, data in fresh() if not data['chat_template_kwargs']['enable_thinking']}
    return [(name, off[name]) for name in NAMES]


if __name__ == '__main__':
    print(json.dumps(requests()))
