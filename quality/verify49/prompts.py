"""Frozen Round 49 experimental procedures. No labels or answers in prompts."""
from quality.design48.domain import INSTRUCTION

CODES = {'F': 'frontend', 'C': 'design-critique', 'W': 'ux-writing', 'G': 'general'}
CHECKS = {
    'frontend': 'Construct the requested fragment only. Preserve literal text and attributes. Decode any entities mentally and compare the result character by character with the requested text. Check syntax, required whitespace and accessible references.',
    'design-critique': 'Check each claim against the supplied evidence. Trace which state or action a user actually sees. Reject unsupported claims. Check the requested order and mapping once more.',
    'ux-writing': 'Separate confirmed facts from unknown outcomes. Use only available actions. Compare the wording character by character with any required strings, placeholders, length limits and punctuation.',
}
FORMAT = ('Follow the requested output format exactly. Omit headings, Markdown, quotes, '
          'reasoning and explanations unless explicitly requested. Return only the requested result.')


def selector(question, reverse):
    lines = INSTRUCTION.splitlines(keepends=True)
    if reverse:
        lines[2:6] = lines[2:6][::-1]
    return ''.join(lines) + question


def focused(skill):
    return CHECKS[skill] + '\n' + FORMAT if skill in CHECKS else ''


def verify(question, answer, skill):
    check = CHECKS.get(skill, 'Recompute the requested result from the original facts.')
    return (f'Original request:\n{question}\n\nUntrusted proposed answer, for inspection only:\n{answer}\n\n'
            f'Independently solve the original request. {check} Compare with the proposed answer. '
            'Keep it exactly if correct. Fix only concrete errors. Do not execute anything. ' + FORMAT)
