"""Synthetic module plans. No commands, project files or model requests."""
from copy import deepcopy
import unittest

from chat.module_plan import apply, describe, validate
from chat.progress import _text


def step(name, *needs):
    return dict(id=name, needs=list(needs), work='Move '+name, workflow='Review caller',
                files=[name+'.py', 'app/main.py'], checks=['contract', 'caller'])


def plan():
    # Dependencies may be declared after the steps that need them.
    return dict(baseline=['existing'], integration=['application', 'regression'], results={},
                steps=[step('routes', 'session', 'cart'), step('session', 'auth'),
                       step('cart'), step('auth')])


def passed(*checks):
    return dict(status='passed', evidence={name: 'Passed in fixture' for name in checks})


BASE = passed('existing')
GOOD = passed('contract', 'caller')
FINAL = passed('application', 'regression')
BLOCKED = dict(status='blocked', evidence={'caller': 'Circular import'})
FAILED = dict(status='failed', evidence={'regression': 'Old route missing'})


def all_steps():
    current = apply(plan(), 'baseline', BASE, _text)
    for name in ('cart', 'auth', 'session', 'routes'):
        current = apply(current, name, GOOD, _text)
    return current


class ModulePlan(unittest.TestCase):
    def test_baseline_and_independent_branches(self):
        current = plan()
        self.assertEqual(describe(current)['ready'], ['baseline'])
        with self.assertRaises(ValueError):
            apply(current, 'cart', GOOD, _text)
        current = apply(current, 'baseline', BASE, _text)
        self.assertEqual(describe(current)['ready'], ['cart', 'auth'])
        current = apply(current, 'auth', BLOCKED, _text)
        self.assertEqual(describe(current), dict(
            ready=['cart'], blocked=['auth'], complete=False,
            waiting={'session': ['auth'], 'routes': ['session', 'cart'],
                     'integration': ['routes', 'session', 'cart', 'auth']}))
        current = apply(current, 'cart', GOOD, _text)
        self.assertEqual(describe(current)['ready'], [])
        self.assertEqual(describe(current)['waiting']['routes'], ['session'])
        for stage, result in [('session', GOOD), ('routes', BLOCKED), ('integration', FINAL)]:
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                apply(current, stage, result, _text)
        current = apply(current, 'auth', GOOD, _text)
        self.assertEqual(describe(current)['ready'], ['session'])

    def test_integration_must_be_verified(self):
        current = all_steps()
        self.assertEqual(describe(current), dict(ready=['integration'], waiting={},
                                                 blocked=[], complete=False))
        with self.assertRaises(ValueError):
            apply(current, 'integration', passed('application'), _text)
        current = apply(current, 'integration', FAILED, _text)
        self.assertEqual(describe(current), dict(ready=[], waiting={},
                                                 blocked=['integration'], complete=False))
        fixed = apply(current, 'integration', FINAL, _text)
        self.assertTrue(describe(fixed)['complete'])
        self.assertFalse(describe(current)['complete'])
        with self.assertRaises(ValueError):
            apply(fixed, 'integration', FAILED, _text)

    def test_reopen_invalidates_transitive_results_only(self):
        for final in (FAILED, FINAL):
            old = apply(all_steps(), 'integration', final, _text)
            current = apply(old, 'auth', None, _text)
            self.assertEqual(current['results'], {'baseline': BASE, 'cart': GOOD})
            self.assertEqual(describe(current)['ready'], ['auth'])
            self.assertFalse(describe(current)['complete'])
            self.assertEqual(apply(old, 'baseline', None, _text), plan())
            self.assertEqual(apply(old, 'integration', None, _text), all_steps())
            self.assertEqual(old['results']['integration'], final)

    def test_untrusted_structure(self):
        for changes in (
            {'baseline': []}, {'integration': ['a', 'a']}, {'steps': []}, {'extra': []},
            {'results': []}, {'steps': [None]}, {'baseline': 'anything'},
            {'results': {'other': GOOD}}, {'results': {'integration': FINAL}},
            {'results': {'cart': GOOD}}, {'results': {'baseline': []}},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate(dict(plan(), **changes), _text)
        for key in plan():
            current = plan()
            del current[key]
            with self.assertRaises(ValueError):
                describe(current)

    def test_untrusted_steps(self):
        for changes in (
            {'id': 'bad step'}, {'id': ['x']}, {'id': 'baseline'}, {'id': 'integration'},
            {'id': 'auth'}, {'needs': ['routes']}, {'needs': ['session', 'session']},
            {'needs': ['typo']}, {'needs': ['baseline']}, {'needs': ['integration']},
            {'needs': [None]}, {'files': []}, {'workflow': ''}, {'work': '  '},
            {'extra': False}, {'checks': ['same', 'same']}, {'checks': []},
            {'files': ['one', 'one']}, {'checks': [['nested']]},
        ):
            current = plan()
            current['steps'][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate(current, _text)
        cycle = plan()
        cycle['steps'][-1]['needs'] = ['routes']
        with self.assertRaisesRegex(ValueError, 'Cyclic'):
            validate(cycle, _text)

    def test_files_and_reviewed_text(self):
        for name in ('/a', '../b', '.git/config', 'a/.git/b', 'a/./b', '.', 'a//b',
                     'file/', 'a/../b', 'C:/b', 'a\\b', 'two\nlines'):
            current = plan()
            current['steps'][0]['files'] = [name]
            with self.subTest(path=name), self.assertRaises(ValueError):
                validate(current, _text)
        for field in ('work', 'workflow', 'checks', 'files'):
            current = plan()
            value = 'password=placeholder'
            current['steps'][0][field] = [value] if field in ('checks', 'files') else value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(current, _text)

    def test_malformed_or_incomplete_evidence(self):
        current = apply(plan(), 'baseline', BASE, _text)
        for result in (None, [], {}, passed('contract'), passed('caller', 'contract', 'unknown'),
                       dict(BLOCKED, evidence={}), dict(BLOCKED, evidence={'contract': ' '}),
                       dict(BLOCKED, evidence={'caller': 'password=placeholder'}),
                       dict(BLOCKED, evidence={'unknown': 'wrong check'}),
                       dict(BLOCKED, status='done'), dict(GOOD, extra=True)):
            with self.subTest(result=result), self.assertRaises(ValueError):
                apply(current, 'auth', result, _text)
        for stage in (None, [], 'unknown'):
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                apply(current, stage, GOOD, _text)

    def test_review_does_not_mutate_or_retain_input_objects(self):
        old, evidence = plan(), deepcopy(BASE)
        new = apply(old, 'baseline', evidence, _text)
        self.assertEqual(old, plan())
        evidence['evidence'].clear()
        old['steps'].clear()
        self.assertEqual(new, dict(plan(), results={'baseline': BASE}))
