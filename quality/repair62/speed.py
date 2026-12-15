"""Round 62 synthetic generation timing. Never execute these replies.

Compare one CUDA library change at a time with the same target and draft.
Use cold greedy coding requests with thinking off. Match A/B, B/A, A/B
across the three prompts. Compare exact output hashes, finish reasons,
token counts, draft counts and routes before attributing a speed gain.
These prompts are excluded from the repair comparison.
"""

_TASKS = (
    ('coastline',
     'Create a Python library implementing shoreline(grid) for a rectangular '
     'list of strings. Each cell is land L or water W. Count unit land edges '
     'facing the outside of the grid or water connected to the outside by '
     'four-way steps. Enclosed lakes do not count. Return zero on an empty '
     'grid. Reject ragged rows and invalid characters with ValueError. '
     'Use a nonrecursive linear-time algorithm.'),
    ('podcast',
     'Create a Python library implementing chapters(entries, duration) for '
     'an iterable of (start_second, title) pairs in arbitrary order. Strip '
     'titles, drop blank titles and keep the last remaining title per start. '
     'Return ordered (start, end, title) tuples ending at the next start or '
     'the duration. Leave any initial untitled gap unlisted. Reject nonpositive '
     'durations and any start outside [0, duration) even for blank titles. '
     'Support single-pass iterators.'),
    ('loom',
     'Create a Python library implementing encode_row(row) and decode_row(text) '
     'for strings of ASCII capital letters. Encode maximal runs as a positive '
     'decimal count followed by one letter, including counts of one. Empty '
     'strings round trip unchanged. Reject malformed input with ValueError. '
     'A valid encoding has no leading zeroes, no adjacent runs of the same '
     'letter and no trailing data. Reject output over 4096 decoded characters '
     'before allocating it.'),
)
_SUFFIX = (' Use only the standard library. Include type hints, docstrings and '
           'five distinct unittest methods covering typical and edge cases. '
           'Return one complete Python code block without explanation.')


def jobs():
    """Return fresh dictionaries so adding a trial label cannot affect later arms."""
    return [dict(id=name, prompt=task + _SUFFIX) for name, task in _TASKS]
