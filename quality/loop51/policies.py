"""Development menu. Only the request text is passed to the route selector."""
from chat.specialists import select

STEPS = {
    'signature': (
        'Keep the given signature. Check the examples. For code-only requests start directly with the source without backticks.',
        'Check input bounds, negative values, ties and the empty case where permitted. '
        'Ensure all names are defined and preserve the signature. Output code only.',
        'Trace the proposed function on one normal input and one edge case before returning it.',
        'Identify the invariant that must hold after each step. Validate it against the examples.',
        'Use a small counterexample to distinguish plausible interpretations. Honour the docstring.',
    ),
    'function': (
        'Match the callable in the examples, including argument order and result type. For code-only requests omit backticks.',
        'Infer the precise contract from all supplied examples. Check rounding, ordering and types. '
        'Return a complete implementation including imports.',
        'Work backwards from example results to a general rule. Check a new input independently.',
        'Prefer simple standard library operations. Verify imports and avoid modifying the arguments.',
        'Check for off-by-one, ordering and type errors against the given caller before answering.',
    ),
    'math': (
        'Identify what remains after each event. Check units. Return the requested final format.',
        'Track each quantity with its own unit, time and owner. Apply changes in order, check '
        'the final quantity by substitution and follow the required output format exactly.',
        'Find the unknown first and work backwards from it. Distinguish the total from the change.',
        'Check the calculation another way and verify that the result answers the exact question.',
        'Translate the facts to equations. Keep exact arithmetic and apply rounding only at the end.',
    ),
    'constraints': (
        'Check every literal, position, count and delimiter. Return only the requested output.',
        'Make a private checklist of the constraints. Reserve the required opening and ending, '
        'then fit content to the requested count. Verify the actual final text before returning it.',
        'Work from the tightest restriction first. Avoid accidental repetitions, preambles and extra lines.',
        'Respect all case, punctuation, length and structural requirements. Check the response word by word.',
        'Construct a valid outline, fill it and silently verify every instruction on the finished response.',
    )
}


def route(text):
    choice = select(text, format_hint=True, trial=True) or {}
    return choice.get('variant', choice.get('key', 'general')), choice.get('guidance', '')


def render(text, policy):
    key, guidance = route(text)
    if policy == 'direct':
        return text, key
    if policy != 'profile' and key in STEPS:
        guidance = STEPS[key][int(policy)]
        if key in ('signature', 'function') and int(policy) >= 1:
            guidance += ' When asked for bare code, omit Markdown and start with the first line of source.'
    return text + ('\n\n' + guidance if guidance else ''), key
