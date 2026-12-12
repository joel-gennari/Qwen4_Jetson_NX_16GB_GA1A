"""Verify behavior and individual fault sensitivity for repository-inspired fixtures."""
import unittest

from quality.round19.history import TASKS
from quality.round19 import test_projects as base


class Fixed:
    def anchor_number(rows, symbol):
        return max((hits, hits > 0 and name == symbol, -i) for i, (hits, name) in enumerate(rows))[2] * -1 + 1

    def excerpt_text(number, lines):
        return lines[number - 1]

    def auto_budget(words, hard, work):
        return 1536 if hard or words >= 100 else 512 if work or words >= 35 else 0

    def can_send(budget, tokens, messages, capacity):
        return tokens + 64 * messages + 128 + (3072 if budget else 2048) <= capacity

    def path_note(paths, scope, note):
        return note if scope in paths or './' + scope in paths else ''

    def compose_turn(note, source, question):
        return '\n\n'.join(t for t in [source, note, question] if t)


class Broken:
    def anchor_number(rows, symbol):
        return 1 + [row[0] for row in rows].index(max(row[0] for row in rows))

    def excerpt_text(number, lines):
        return lines[number - 1].strip()

    def auto_budget(words, hard, work):
        return 0 if hard else 512 if work or words >= 35 else 0

    def can_send(budget, tokens, messages, capacity):
        return tokens + 64 * messages + 128 + 2048 + budget < capacity

    def path_note(paths, scope, note):
        return note if any(scope in path for path in paths) else ''

    def compose_turn(note, source, question):
        return '\n\n'.join([source, note, question])


class Caller:
    def declaration_preview(anchor_number, excerpt_text, rows, symbol, lines):
        return excerpt_text(anchor_number(rows, symbol), lines)

    def auto_context(auto_budget, can_send, words, hard, work, tokens, messages, capacity):
        return can_send(auto_budget(words, hard, work), tokens, messages, capacity)

    def scoped_preview(path_note, compose_turn, paths, scope, note, source, question):
        return compose_turn(path_note(paths, scope, note), source, question)


class RepositoryFixtures(unittest.TestCase):
    check_signature = base.ProjectFixtures.check_signature
    check_cases = base.ProjectFixtures.check_cases

    def test_repository_contracts(self):
        for project, issue, a, b, caller in TASKS:
            for name, params, spec, wrong, visible, hidden in (a, b):
                with self.subTest(project=project, function=name):
                    self.assertTrue(issue and spec)
                    fixed, broken = getattr(Fixed, name), getattr(Broken, name)
                    self.check_signature(fixed, params)
                    self.check_signature(broken, params, wrong)
                    self.check_cases(visible, hidden, fixed, [broken], params)
            with self.subTest(project=project, function='pipeline'):
                params, expression, visible, hidden = caller
                call = getattr(Caller, project)
                self.check_signature(call, f'{a[0]}, {b[0]}, {params}', expression)
                aa, bb = getattr(Fixed, a[0]), getattr(Fixed, b[0])
                x, y = getattr(Broken, a[0]), getattr(Broken, b[0])
                self.check_cases(visible, hidden, lambda *args: call(aa, bb, *args),
                                 [lambda *args: call(x, y, *args), lambda *args: call(x, bb, *args),
                                  lambda *args: call(aa, y, *args)], params)
