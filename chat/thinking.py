"""Local, opt-in estimate based solely on the latest user request."""
import re

BUDGETS = {'off': 0, 'short': 512, 'full': 1536}
HARD = re.compile(
    r'\b(?:debug\w*|diagnos\w*|race|concurren\w*|deadlock\w*|atomic\w*|'
    r'architect\w*|multi[- ]file|across files|business logic|invariants?|'
    r'shortest path|dynamic programming|edge cases?|rollback)\b', re.I)
WORK = re.compile(
    r'\b(?:fix|repair|implement|write|create|optimi[sz]e|refactor|review|'
    r'design|investigate|test|tests|algorithm|patch)\b', re.I)


def select(question, mode):
    # Keep older local clients using the checkbox working.
    if type(mode) is bool:
        mode = 'full' if mode else 'off'
    if mode == 'auto':
        prose = re.sub(r'```.*?(?:```|$)|~~~.*?(?:~~~|$)|`[^`]*`', ' ', question, flags=re.S)
        if HARD.search(prose) or len(prose.split()) >= 100:
            return 'full'
        if WORK.search(prose) or len(prose.split()) >= 35:
            return 'short'
        return 'off'
    if isinstance(mode, str) and mode in BUDGETS:
        return mode
    raise ValueError('Choose a thinking mode.')
