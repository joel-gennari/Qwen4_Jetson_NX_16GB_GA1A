"""Test preservation of markup literals on small constrained frontend requests."""
import json
from pathlib import Path
import sys

from quality.adaptive47.prepare import stage
from .bench import checked
from .candidate import revised
from .outcomes import BANK

CHECK = ('For exact output return the requested snippet alone, without Markdown or explanation. '
         'Check that decoding any entities reproduces every original letter, space and symbol. '
         'Preserve required whitespace in CSS expressions.')
FRESH = [
    ('food', 'Create an HTML label with no attributes. Visible text: Fish & Chips. '
     'Encode the ampersand as &amp; and keep the spaces. Return only the label element.',
     '<label>Fish &amp; Chips</label>'),
    ('total', 'Write a CSS declaration for width. Use calc to subtract 12px from 100%. '
     'Use one space on both sides of the minus sign and no other whitespace. '
     'Include the semicolon. Return only the declaration.', 'width:calc(100% - 12px);'),
    ('link', 'Build a link in HTML. Use just href="/events" with visible text Arts & Crafts > Music. '
     'Encode ampersand and greater-than with lowercase named entities. Return only the anchor '
     'element with double quotes and no extra spaces.', '<a href="/events">Arts &amp; Crafts &gt; Music</a>'),
    ('gap', 'Write a CSS declaration setting gap to the sum of 2rem and 4px, in that order. '
     'Use calc with a space on either side of + and no other spaces. Return only the declaration '
     'including its semicolon.', 'gap:calc(2rem + 4px);'),
    ('terms', 'Create a span in HTML without attributes. Its text must display Terms <v2> & FAQ. '
     'Use lowercase named entities for both angle brackets and the ampersand. Return only the '
     'element without added whitespace.', '<span>Terms &lt;v2&gt; &amp; FAQ</span>'),
    ('place', 'Write a CSS grid-row declaration placing the item in rows 3 through 5 inclusive '
     'in an eight-row grid. Use positive line numbers and a slash. Return only the declaration '
     'without spaces and include the semicolon.', 'grid-row:3/6;'),
]
CASES = [(key, text, goal) for key, target, text, goal in BANK if target == 'F'] + FRESH


def jobs():
    baseline = revised('frontend')
    arms = [('direct', ''), ('current', '\n\n' + baseline),
            ('literal', '\n\n' + baseline + '\n' + CHECK)]
    result = []
    for i, (key, text, _) in enumerate(CASES):
        j = i % len(arms)
        result.append(dict(id=key, requests=[[name, text + suffix, 512]
                                             for name, suffix in arms[j:] + arms[:j]]))
    return result


if __name__ == '__main__':
    root = Path(sys.argv[2])
    if sys.argv[1] == 'prepare':
        stage(root, jobs())
    else:
        limits, rows, outputs = checked(root, jobs())
        targets = {key: goal for key, _, goal in CASES}
        for row, output in zip(rows, outputs):
            row['passed'] = output.strip() == targets[row['id']] and row['finish'] == 'stop'
            row['split'] = 'fresh' if row['id'] in {x[0] for x in FRESH} else 'replay'
        print(json.dumps(dict(guard=limits, rows=rows), indent=2))
