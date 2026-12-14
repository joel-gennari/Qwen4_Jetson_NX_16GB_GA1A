"""Independent short cases for the formatting reminder. Send only the question."""
import re


CASES = [
    dict(id='html_rights', question=(
        'Write HTML using <small>TEXT</small>. Replace TEXT with «© 2031» '
        'without the guillemets. Encode © as the named entity &copy; and keep '
        'the space. Return only the completed element.')),
    dict(id='css_delay', question=(
        'Write a CSS animation-delay declaration for 350 milliseconds. Use '
        'seconds with a leading zero and two decimal places. Return only the '
        'lowercase declaration with a final semicolon and no whitespace.')),
    dict(id='html_units', question=(
        'Build an HTML element using <b>7 kg</b>. Replace the single space '
        'with the named HTML entity &nbsp; for a nonbreaking space. '
        'Return only the changed element.')),
    dict(id='css_frame', question=(
        'Write one CSS border declaration. Use width 2px, style dashed and '
        'color teal in that order. Return only the lowercase declaration '
        'with single spaces between values, no other spaces and a final semicolon.')),
    dict(id='html_brand', question=(
        'Create HTML for the exact template <em>TEXT</em>. Set TEXT to '
        '«Oak & Elm» without the guillemets. Encode the ampersand as &amp; '
        'and preserve both spaces. Return only the element.')),
    dict(id='css_flex', question=(
        'Write a CSS flex shorthand declaration with basis 75px, grow factor '
        '2 and shrink factor 0. Use grow, shrink, basis order. Return only the '
        'lowercase declaration with one space between values, no other spaces '
        'and a trailing semicolon.')),
]


_EXPECTED = {
    'html_rights': '<small>&copy; 2031</small>',
    'css_delay': 'animation-delay:0.35s;',
    'html_units': '<b>7&nbsp;kg</b>',
    'css_frame': 'border:2px dashed teal;',
    'html_brand': '<em>Oak &amp; Elm</em>',
    'css_flex': 'flex:2 0 75px;',
}


def grade(case, text):
    """Require exact inner characters. Count simple wrappers separately."""
    answer = text.strip()
    goal = _EXPECTED[case['id']]
    if answer == goal:
        return []
    fence = re.fullmatch(r'```[\w+-]*[ \t]*\n(.*?)\n```', answer, re.DOTALL)
    if fence and fence[1].strip() == goal:
        return ['format']
    if any(answer == mark + goal + mark for mark in ('`', '**', '"', "'")):
        return ['format']
    return ['snippet']


def check_bypass():
    """Verify the pre-trial automatic route with and without the exception."""
    from unittest.mock import patch
    from chat import specialists

    impossible = re.compile(r'(?!)')
    for case in CASES:
        text = case['question']
        if specialists.select(text) is not None:
            raise AssertionError(case['id'] + ' did not bypass')
        with patch.multiple(specialists, ENCODING=impossible, DECLARATION=impossible):
            result = specialists.select(text)
            if not result or result['key'] != 'frontend' or result['source'] != 'Automatic':
                raise AssertionError(case['id'] + ' was not a frontend candidate')


if __name__ == '__main__':
    check_bypass()
