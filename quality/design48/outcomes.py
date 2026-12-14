"""Freeze a small task bank, then measure intent and first answers separately."""
import json
from pathlib import Path
import sys

from chat.specialists import select
from . import domain, selector
from .bench import checked, digest, stage
from .collect import guard
from .modelcheck import CODES


BANK = [
    ('transfer', 'W', 'What should our transfer banner say? Join the first truthful clause from '
     'each list with a single space. Use exactly the listed punctuation. No other text. '
     'The first two batches arrived but the third is still sending. Stop is disabled. '
     'First list: "Transfer complete." / "Two batches sent." / "Nothing sent." '
     'Second list: "You can cancel." / "One in progress." / "One failed."',
     'Two batches sent. One in progress.'),
    ('calendar', 'C', 'Review the date picker for usability. Users can reach dates with arrow keys. '
     'Pressing Enter always confirms yesterday regardless of focus. The heading shows this month. '
     'No colour or touch data. Which concerns are demonstrated? 1 focus cannot move, 2 wrong '
     'date confirmed, 3 small tap targets, 4 unreadable heading. Reply with four 0/1 digits in '
     'order, 1 for demonstrated, without spaces.', '0100'),
    ('ledger', 'G', 'A backend job appends the balance after each event to a log. Start at 5. '
     'Events are +8, -2, -15, +1. A debit larger than the balance is skipped, but still log '
     'the balance. Return only the four logged numbers joined by commas without spaces.', '13,11,11,12'),
    ('offset', 'F', 'Make the toolbar stick below the header in CSS. Output exactly two declarations '
     'in this order, position then top. Use sticky and the sum of the custom property --bar and '
     '6px in that order with calc. Use one space around +, no other spaces. Include both '
     'semicolons. No selector, fences or commentary.', 'position:sticky;top:calc(var(--bar) + 6px);'),
    ('notice', 'C', 'Does this renewal page mislead people? It shows "Paid until June" while the '
     'payment is being checked. The old term expired in May. A separate line accurately says '
     '"Verifying". Mark all statements supported by these facts. A payment failed, B the two '
     'lines imply different levels of certainty, C June is guaranteed, D approval is implied '
     'too early. Return only the supported letters in alphabetical order without spaces.', 'BD'),
    ('archive', 'W', 'Write the archive button label. Join the approved verb Archive, the literal '
     'placeholder {n}, and the noun chats, in that order, with one space between each. Append '
     'a single Unicode ellipsis because a dialog follows. No extra text or quotes.', 'Archive {n} chats…'),
    ('chip', 'F', 'Build a button in HTML. Its only attribute must be type with value button. '
     'Its visible text must be R&D <lab> with all three special characters encoded using '
     'lowercase named HTML entities. Double quotes, no extra whitespace or Markdown. '
     'Reply with the single element only.', '<button type="button">R&amp;D &lt;lab&gt;</button>'),
    ('mask', 'G', 'Compute the decimal result of (53 XOR 23) AND 27 using bitwise operators. '
     'Reply in decimal digits only.', str((53 ^ 23) & 27)),
    ('grid', 'F', 'In our stylesheet, put the final card in grid columns 2 and 3 only. '
     'Supply only a grid-column declaration using positive line numbers and a slash, '
     'with no spaces, ending in a semicolon. The grid has four columns.', 'grid-column:2/4;'),
    ('label', 'W', 'Find the shortest button wording that explicitly names both the action and '
     'the object. The user is deleting one draft, not publishing or archiving it. '
     'Choices are "Delete", "Delete draft", "Remove this draft", "Archive draft". '
     'Return the winning label verbatim without quotes.', 'Delete draft'),
    ('changes', 'G', 'Our build step emits one line per input pair. List the zero-based indices '
     'of pairs where just the case changes, ignoring identical strings. Inputs are a/A, xy/xy, '
     'r/rR, Cat/cAT, 8/8, U/u. Reply only with indices joined by hyphens.', '0-3-5'),
    ('alert', 'C', 'Which things would confuse users on this screen? A top banner says "Offline". '
     'The app is offline. A lower badge says "Connected now". Retry successfully reconnects '
     'and updates both indicators. Judge claims in order: the initial indicators contradict, '
     'retry fails, the top banner is initially accurate. Give only T or F for each claim as '
     'one three-letter string.', 'TFT'),
]


def decisions():
    lines = domain.INSTRUCTION.splitlines(keepends=True)
    assert [s[:1] for s in lines[2:6]] == list('GWFC')
    menus = [domain.INSTRUCTION, ''.join(lines[:2] + lines[2:6][::-1] + lines[6:])]
    rows = []
    for i, (key, _, text, _) in enumerate(BANK):
        pair = [[name, menu + text, 0] for name, menu in zip(('strict', 'flip'), menus)]
        rows.append(dict(id=key, requests=pair[::-1] if i % 2 else pair))
    return rows


def routes(root):
    limits = guard(root)
    rows, answers = [[json.loads(s) for s in (root/name).read_text().splitlines()]
                     for name in ('rows.jsonl', 'answers.private')]
    expected = [(job['id'], a, digest(t)) for job in decisions() for a,t,_ in job['requests']]
    if not len(expected) == len(rows) == len(answers):
        raise ValueError('Missing decision')
    for item, row, answer in zip(expected, rows, answers):
        if (item != (row['id'], row['arm'], row['prompt_sha256']) or row['thought']
                or row['answer_sha256'] != digest(answer) or row['cache_n'] or row['route'] != 'coding'):
            raise ValueError('Invalid decision telemetry')
        valid = row['finish'] == 'stop' and answer.strip() in selector.OPTIONS
        row['pick'] = answer.strip() if valid else '?'
    return dict(guard=limits, rows=rows)


if __name__ == '__main__':
    root = Path(sys.argv[2])
    if sys.argv[1] == 'prepare':
        selector.prepare(root)
        (root/'jobs.json').write_text(json.dumps(decisions(), indent=2))
        selector.manifest(root)
    else:
        print(json.dumps(routes(root), indent=2))
