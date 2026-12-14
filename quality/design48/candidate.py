"""Three independent, task-specific final checks for controlled comparison."""
from .bench import GENERAL, RELEASED


EXTRA = {
    'design-critique': 'Prioritize the blocker that matters for the stated goal. Check that the remedy actually reaches that goal while preserving each requested interaction.',
    'ux-writing': 'List the required facts silently. Distinguish what succeeded, where it happened and what remains unknown. For a character limit, draft well below it, count spaces and placeholders, then shorten again if needed.',
    'frontend': 'Trace each state and inspect boundary values including fractional widths. Check selector scope, box sizing, padding and borders, and verify that accessible references resolve to the right element.',
}


def revised(skill):
    return RELEASED['profiles'][skill]+'\n'+EXTRA[skill]+' '+GENERAL
