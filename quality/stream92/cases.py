"""Frozen development tasks. Never evaluate model output."""

import ast
import re

if __package__:
    from chat.stream_sections import Plan
else:
    from stream_sections import Plan

# First 200 lines stay fixed. The final twenty declarations change.
FORMATS = {
    'python': (
        'Write a Python module of integer constants. One assignment per line.',
        'For each integer n from {} through {} inclusive, write {}n = n, replacing both n with the decimal number.',
        r'{}(\d+)\s*=\s*(\d+)',
    ),
    'javascript': (
        'Write JavaScript constants, one declaration per line.',
        'For each integer n from {} to {} inclusive, write const {}n = n; using the number in both places.',
        r'const\s+{}(\d+)\s*=\s*(\d+);',
    ),
    'css': (
        'Write CSS custom property declarations for the inside of an existing :root block. One declaration per line.',
        'For every integer n from {} through {} inclusive, write --{}n: npx; using the decimal integer twice.',
        r'--{}(\d+):\s*(\d+)px;',
    ),
}


def plan(name, revised):
    if name == 'functions':

        def group(start, end, op):
            return (
                f'For every integer n from {start} to {end} inclusive, define function '
                f'shift_n(x) returning x {op} n. Replace both n with the integer.',
                (end - start + 1) * 2,
            )

        return Plan(
            name,
            'Python module. Each function must use exactly two lines, '
            'a def line then a single indented return. No blank lines or comments. '
            'Use this exact two-line layout for each function, starting with:\n'
            'def shift_100(x):\n    return x + 100',
            (group(100, 149, '+'), group(150, 199, '-' if revised else '+'), group(200, 209, '+')),
        )
    intro, rule, _ = FORMATS[name]
    return Plan(
        name,
        intro,
        tuple(
            (rule.format(i, i + size - 1, label), size)
            for i, size, label in ((100, 200, 'PORT_'), (300, 20, 'AUX_' if revised else 'TEST_'))
        ),
    )


def valid(spec, count, text):
    if not 1 <= count <= len(spec.sections) or spec != plan(spec.scope, True):
        return False
    lines = text.removesuffix('\n').split('\n')
    if len(lines) != sum(n for _, n in spec.sections[:count]):
        return False
    if spec.scope == 'functions':
        if len(text) > 32768:
            return False
        expected = ''.join(
            f'def shift_{n}(x):\n    return x {"-" if 150 <= n <= 199 else "+"} {n}\n'
            for n in range(100, 100 + len(lines) // 2)
        )
        try:
            return ast.dump(ast.parse(text)) == ast.dump(ast.parse(expected))
        except (ValueError, SyntaxError, RecursionError):
            return False
    for i, line in enumerate(lines, 100):
        label = 'PORT_' if i < 300 else 'AUX_'
        m = re.fullmatch(FORMATS[spec.scope][2].format(label), line.strip())
        if not m or m.groups() != (str(i), str(i)):
            return False
    return True
