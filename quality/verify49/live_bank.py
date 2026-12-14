"""Fresh delivery cases. Send only question text with the externally chosen workflow.

These are independent browser and editor smoke tests, not paired measurements.
Keep the answer key on the grading host. Never execute or render answers.
"""
import re


CASES = [
    dict(id='intermission', path='browser', skill='frontend', question=(
        'Build an HTML time element for the end of our interval. It begins at '
        '18:47 and lasts 25 minutes. Use the exact template '
        '<time datetime="HH:MM">H:MM PM</time>. Replace HH:MM with the end time '
        'in 24-hour form and H:MM with that same time in 12-hour form, without '
        'a leading zero on the hour. Keep the uppercase PM. '
        'Return only the completed element on one line without Markdown.')),
    dict(id='bookmarks', path='browser', skill='design-critique', question=(
        'Review this screen for usability. In a bookmark list, pressing the star '
        'adds that page to favorites. The star visibly fills, but its accessible '
        'name stays "Add to favorites" and its announced pressed state stays false. '
        'The saved page appears in favorites. Judge only the supplied evidence. '
        'A The save failed. B The announced state conflicts with the visible state. '
        'C Keyboard activation is impossible. D The accessible name still describes '
        'adding the already saved page. Return only the letters of the proved '
        'findings in alphabetical order with no separators.')),
    dict(id='captions', path='browser', skill='ux-writing', question=(
        'Write the confirmation message for our subtitle editor. Translation into '
        '{lang} has finished but publication is awaiting approval. For the heading '
        'choose the accurate phrase from "Translation ready", "Translation failed" '
        'and "Subtitles published". On the next line use "Awaiting approval for '
        '{lang}." if approval is pending, otherwise "Approved for {lang}." '
        'Keep the literal placeholder. Return only the two lines without quotes.')),
    dict(id='elevation', path='editor', skill='design-critique', question=(
        'The hiking trail summary shows a start elevation of 350 m, a finish '
        'elevation of 520 m and a net rise of 190 m. The separate cumulative '
        'ascent figure is 240 m. No intermediate elevations are given. '
        'Which claims about this display are supported? '
        '1 The net rise is overstated. 2 A cumulative ascent of 240 m is '
        'impossible. 3 The net rise should be 170 m. 4 The start is higher '
        'than the finish. Use Y for supported and N otherwise. Return only four '
        'uppercase letters in claim order with no spaces.')),
    dict(id='carouselgap', path='editor', skill='frontend', question=(
        'Our carousel track has 488px of inner width, four equal cards of 110px '
        'each and three equal gaps between adjacent cards. No space remains at '
        'either end. Fill in the CSS template .track{column-gap:Npx} by replacing '
        'N with the integer width of a single gap. Return only the exact rule '
        'with no spaces, trailing semicolon or code fence.')),
    dict(id='seats', path='editor', skill='ux-writing', question=(
        'Our workspace licensing badge needs the current seat count. Fifteen '
        'seats are included, seven are assigned, three other seats are reserved '
        'for pending invitations and the rest are free. The approved badge '
        'pattern is "F free · R reserved · T total". Replace F, R and T with '
        'decimal counts. Preserve both middle dots and all spaces. Return only '
        'the badge text without quotation marks.')),
]


_EXPECTED = {
    'intermission': '<time datetime="19:12">7:12 PM</time>',
    'bookmarks': 'BD',
    'captions': 'Translation ready\nAwaiting approval for {lang}.',
    'elevation': 'YNYN',
    'carouselgap': '.track{column-gap:16px}',
    'seats': '5 free · 3 reserved · 15 total',
}


def grade(case, text):
    """Require exact visible answers apart from surrounding whitespace."""
    answer = text.strip()
    target = _EXPECTED[case['id']]
    if answer == target:
        return []
    fence = re.fullmatch(r'```[\w+-]*[ \t]*\n(.*?)\n```', answer, re.DOTALL)
    if fence and fence[1].strip() == target:
        return ['format']
    if any(answer == mark + target + mark for mark in ('`', '**', '"', "'")):
        return ['format']
    if '\n' in target and answer == target.replace('\n', ' '):
        return ['format']
    return ['mismatch']
