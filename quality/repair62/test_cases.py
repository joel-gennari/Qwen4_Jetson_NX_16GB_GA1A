"""Test the question bank using handwritten implementations inside the restricted grader."""
import hashlib
import json
from textwrap import indent
import unittest

from quality.grade import grade
from quality.repair62.cases import CASES, jobs
from quality.response_format import function


# These reference implementations use different algorithms from the oracles.
# The paired substitutions inject an error into an otherwise valid helper.
REFERENCES = {
    'badges': ("""while floor in used:
    floor += 1
return floor""", 'while floor', 'if floor'),
    'notes': ("""result = ''
i = 0
while i < len(text):
    if text[i:i+2] == '~~':
        result += '~'
        i += 2
    else:
        result += ' ' if text[i] == '~' else text[i]
        i += 1
return result""", "result += '~'", "result += ' '"),
    'edits': ("""out = []
for event in events:
    label = event[-1]
    if label in out:
        out.remove(label)
    if len(event) == 1:
        out.append(label)
return out""", 'if label in out:', 'if label in out and len(event) == 2:'),
    'mosaic': ("""rows, cols = len(board), len(board[0])
out = []
for total in range(rows + cols - 1):
    diagonal = [board[r][total-r] for r in range(rows) if 0 <= total-r < cols]
    out.extend(diagonal[::-1] if total % 2 else diagonal)
return out""", 'if total % 2', 'if total % 2 == 0'),
    'gears': ("""for i in range(len(ring)):
    if all(a == b or b == '?' for a, b in zip(ring, mask)):
        return i
    ring = ring[1:] + ring[:1]
return -1""", "or b == '?'", ''),
    'syllables': ("""dist = {0: 0}
for i in range(len(text)):
    if i in dist:
        for word in words:
            if text[i:].startswith(word):
                j = i + len(word)
                dist[j] = min(dist.get(j, j), dist[i] + 1)
return dist.get(len(text), -1)""", 'min(dist.get(j, j), dist[i] + 1)', 'dist[i] + 1'),
    'seats': ("""total = sum(weights)
out = [count*w // total for w in weights]
order = sorted(range(len(out)), key=lambda i: (-(weights[i] * count % total), i))
for i in order[:count-sum(out)]:
    out[i] += 1
return out""", 'total), i)', 'total), -i)'),
    'lanterns': ("""def linear(seq):
    a, b = 0, 0
    for x in seq:
        a, b = b, max(b, a + x)
    return b
if len(values) <= 1:
    return linear(values)
return max(linear(values[1:]), linear(values[:-1]))""",
                 'return max(linear(values[1:]), linear(values[:-1]))', 'return linear(values)'),
    'ferry': ("""cost = [0, tolls[0]]
for i in range(1, len(tolls)):
    cost.append(tolls[i] + min(cost[-1], cost[-2] + (fee if i == 1 else 0)))
return cost[-1]""", 'fee if i == 1 else 0', 'fee'),
    'history': ("""letters, redo = [], []
for c in commands:
    if c == '<':
        if letters:
            redo.append(letters.pop())
    elif c == '>':
        if redo:
            letters.append(redo.pop())
    else:
        letters.append(c)
        redo = []
return ''.join(letters)""", '        redo = []', '        pass'),
    'tiles': ("""tokens = [n for n in line if n]
out = []
while tokens:
    n = tokens.pop(0)
    if tokens and tokens[0] == n:
        n += tokens.pop(0)
    out.append(n)
return out + [0]*(len(line)-len(out))""", 'if tokens', 'while tokens'),
    'relay': ("""seen = {0}
queue = [[0, 0]]
while queue:
    u, d = queue.pop(0)
    if u == target:
        return d
    for a, b in edges:
        if a == u and b not in seen:
            seen.add(b)
            queue.append([b, d+1])
return -1""", 'for a, b in edges', 'for b, a in edges'),
}


class Repairs(unittest.TestCase):
    def test_verified_examples_and_hidden_checks(self):
        for c in CASES:
            with self.subTest(case=c.id):
                code, old, new = REFERENCES[c.id]
                self.assertEqual(code.count(old), 1)
                for faulty, body in enumerate((code, code.replace(old, new))):
                    source = c.signature + '\n' + indent(body, '    ')
                    self.assertEqual(function(source, c.name, c.args), ('plain', source))
                    helper = grade(c.name, source, c.checks)
                    caller = grade('run', c.wrap(source), c.caller_checks + [c.example])
                    if faulty:
                        self.assertIn('wrong', helper)
                        self.assertIn('wrong', caller[:-1])
                        self.assertLessEqual(set(helper + caller), {'pass', 'wrong'})
                    else:
                        self.assertEqual(set(helper + caller), {'pass'})

    def test_isolation(self):
        self.assertEqual(len(CASES), 12)
        self.assertEqual(len({c.id for c in CASES}), 12)
        for c, job in zip(CASES, jobs(), strict=True):
            with self.subTest(case=c.id):
                self.assertEqual(job, {'id': c.id, 'prompt': c.prompt})
                self.assertNotIn(c.example[0], [xs for xs, y in c.caller_checks])
                self.assertTrue(c.checks and c.caller_checks)
                for bank in (c.checks, c.caller_checks):
                    self.assertEqual(len(bank), len({json.dumps(xs) for xs, _ in bank}))
                self.assertEqual(c.prompt.count('Checked example:'), 1)
                self.assertIn(c.signature, c.prompt)
                self.assertNotIn(REFERENCES[c.id][0], c.prompt)

    def test_freeze(self):
        bank = [(c.prompt, c.checks, c.caller_checks) for c in CASES]
        serialized = json.dumps(bank, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(serialized).hexdigest(),
                         '16f250ecfe5c0df9a7caa8d46cf8d3a0174da5d64c77a7012a9e1cbef5731d12')
