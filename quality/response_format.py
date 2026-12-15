"""Bounded, whole-response parsing for synthetic evaluations. Never select between answers."""
import ast
import re


def choice(text):
    if not isinstance(text, str):
        return None
    value = text.strip()
    for left, right in [('', ''), ('**', '**'), ('__', '__'), ('`', '`'),
                        ('(', ')'), ('[', ']'), ('$', '$'), (r'\boxed{', '}')]:
        for letter in 'ABCD':
            if value in (left + letter + right, left + letter + right + '.'):
                return letter
    match = re.fullmatch(r'`{3}(?:text)?[ \t]*\r?\n([A-D])\r?\n`{3}', value)
    return match[1] if match else None


def function(text, name, args):
    """Return a delivery label and intact code. Only the restricted grader can run it."""
    if not isinstance(text, str) or len(text) > 32768:
        return 'format', None
    src = text.strip()
    label = 'plain'
    if src.startswith('```'):
        fence = re.fullmatch(r'`{3}(?:python|py)?[ \t]*\r?\n(.*?)\r?\n`{3}', src, re.S | re.I)
        if not fence or '```' in fence[1]:
            return 'format', None
        label, src = 'fenced', fence[1]
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError):
        return 'parse', None
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        return 'format', None
    fn = tree.body[0]
    spec = fn.args
    if (fn.name != name or fn.decorator_list or spec.posonlyargs or spec.kwonlyargs or
            spec.vararg or spec.kwarg or spec.defaults or [a.arg for a in spec.args] != list(args)):
        return 'signature', None
    return label, src
