"""Fresh exact fragments selected for the Round 48 automatic frontend exception.

Send only each question. The answer key and pre-trial route check stay local.
All grading is on text. No HTML or CSS is interpreted or executed.
"""
import re


CASES = [
    dict(id='html_poster', question=(
        'Build an HTML heading using the exact template <h3>TEXT</h3>. '
        'The raw text between the tags must display exactly «A&B + C&D». '
        'Do not include the guillemets. Encode both ampersands with the lowercase '
        'named HTML entity &amp; and preserve all other characters. '
        'Return only the completed heading on one line.')),
    dict(id='css_minimum', question=(
        'Write one CSS declaration for min-height. Use calc to subtract the '
        'custom property --dock-height from 100dvh, referencing it with var. '
        'Use one space on each side of the subtraction operator and no other '
        'whitespace. Keep the hyphens in the property names intact. '
        'Return only the declaration including its final semicolon.')),
    dict(id='html_training', question=(
        'Create an HTML example using exactly <code>TEXT</code>. Replace TEXT '
        'so the reader sees the literal five characters &amp; including the '
        'semicolon. Encode the single ampersand with the named entity &amp; '
        'and keep the other four characters as written. '
        'Return only the completed element without a code fence.')),
    dict(id='css_padding', question=(
        'Set padding for our card. Write a CSS shorthand declaration using '
        'all four values, top 6px, left 20px, bottom 14px and right 8px. '
        'Use standard clockwise order starting at the top, one space between '
        'values and no other spaces. Return only the lowercase declaration '
        'with its terminating semicolon.')),
    dict(id='html_quote', question=(
        'Implement this HTML element from the exact template '
        '<i data-tag="VALUE">Draft</i>. Set VALUE to the raw string '
        '«K "Blue" & Co» without the guillemets. Use the named entities '
        '&quot; for embedded double quotes and &amp; for the ampersand. '
        'Preserve the template delimiters and spaces. Return only this element.')),
    dict(id='css_range', question=(
        'Write a CSS declaration for font-size. Use clamp with a preferred '
        'value of 3vw, an upper limit of 2rem and a lower limit of 1rem. '
        'Put the arguments in the order required by clamp. '
        'Return only the declaration in lowercase with no whitespace and a '
        'final semicolon.')),
    dict(id='html_keys', question=(
        'Add an HTML keyboard hint with the template <kbd>TEXT</kbd>. '
        'Replace TEXT with «<Alt> & <F4>» omitting the guillemets. Use lowercase '
        'named entities &lt; for each opening angle bracket in TEXT, &gt; for '
        'each closing one and &amp; for the ampersand. Keep the kbd tags literal. '
        'Return only the resulting element with the original internal spaces.')),
    dict(id='css_slide', question=(
        'Write one CSS declaration for transform. The value should consist of '
        'one translate function with a horizontal shift of 7px to the left and '
        'a vertical shift of 11px down. Use the two-argument comma syntax with '
        'x first, no plus sign and no whitespace. Return only the lowercase '
        'declaration with a final semicolon.')),
]


_EXPECTED = {
    'html_poster': '<h3>A&amp;B + C&amp;D</h3>',
    'css_minimum': 'min-height:calc(100dvh - var(--dock-height));',
    'html_training': '<code>&amp;amp;</code>',
    'css_padding': 'padding:6px 8px 14px 20px;',
    'html_quote': '<i data-tag="K &quot;Blue&quot; &amp; Co">Draft</i>',
    'css_range': 'font-size:clamp(1rem,3vw,2rem);',
    'html_keys': '<kbd>&lt;Alt&gt; &amp; &lt;F4&gt;</kbd>',
    'css_slide': 'transform:translate(-7px,11px);',
}


def grade(case, text):
    """Only exact strings pass. Preserve interior whitespace for both domains."""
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
    """Check eligibility using the pre-trial matcher at 9b2d1e2, offline only."""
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
