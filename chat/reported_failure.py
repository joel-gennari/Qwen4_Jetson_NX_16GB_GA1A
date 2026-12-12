"""Choose Short once for a follow-up containing a user-reported failure."""
import re

# Explicit report or common test output in the latest follow-up. Never scan
# retrieved files, past failures, or assistant messages for this signal.
FAILURE = re.compile(
    r'^[ \t]*(?:'
    r'(?:bug|failure|error):[ \t]*\S|'
    r'(?:the )?(?:tests?|build|patch|fix) (?:still )?(?:fails?|failed|is failing|are failing)\b|'
    r'Traceback \(most recent call last\):|'
    r'AssertionError(?:[ \t]*:|[ \t]*$)|'
    r'FAILED[ \t]+\S+::\S+|FAIL[ \t]+\S+\.[jt]sx?\b|'
    r'--- FAIL: Test\w+|FAILED \((?:failures|errors)=[1-9]\d*|'
    r'(?:=+[ \t]+)?[1-9]\d* failed(?:,| in | =+|$)|'
    r'(?:it|this|that|the (?:code|fix|patch)) (?:still )?'
    r"(?:fails|failed|doesn['’]t work|didn['’]t work|isn['’]t working|crashes)\b"
    r')', re.I | re.M)


def select(question, *, followup):
    return 'short' if followup and FAILURE.search(question) else 'off'
