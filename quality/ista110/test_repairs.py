"""Handwritten references for offline validation with the restricted Round 62 worker."""
import ast
import json
from pathlib import Path
import unittest

from quality.ista110.repairs import DEV, HOLDOUT
from quality.repair62.evaluate import check


REFERENCES = {
    'read_frames': """    result = []
    i = 0
    while i < len(data):
        stop = i + 1 + data[i]
        if stop > len(data):
            break
        result.append(data[i+1:stop])
        i = stop
    return result""",

    'solo_ticks': """    count = [0] * end
    for start, stop in spans:
        for t in range(max(start, 0), min(stop, end)):
            count[t] += 1
    return count.count(1)""",

    'fan_cycles': """    active = False
    starts = 0
    for temp in readings:
        if temp >= 8 and not active:
            starts += 1
            active = True
        elif temp <= 3:
            active = False
    return starts""",

    'line_parts': r"""    out = []
    start = 0
    for i, c in enumerate(text):
        if c in '\r\n':
            if c != '\n' or not i or text[i-1] != '\r':
                out.append(text[start:i])
            start = i + 1
    if start < len(text):
        out.append(text[start:])
    return out""",

    'admit_times': """    counts = {}
    accepted = []
    for t in times:
        k = t // width
        counts[k] = counts.get(k, 0) + 1
        if counts[k] <= 2:
            accepted.append(t)
    return accepted""",

    'column_tags': """    columns = []
    for label in labels:
        name = label
        suffix = 2
        while name in columns:
            name = label + str(suffix)
            suffix += 1
        columns.append(name)
    return columns""",

    'page_chunks': """    chunks = []
    for p in pages:
        if chunks and p == chunks[-1][1] + 1 and p - chunks[-1][0] < limit:
            chunks[-1][1] = p
        else:
            chunks.append([p, p])
    return chunks""",

    'fill_samples': """    out = samples[:]
    for i in range(1, len(samples)-1):
        a, b, c = samples[i-1:i+2]
        if b is None and a is not None and c is not None:
            out[i] = (a + c) // 2
    return out""",

    'icon_bytes': """    out = []
    for i, bit in enumerate(bits):
        if i % 8 == 0:
            out.append(0)
        out[-1] += bit << (7 - i % 8)
    return out""",

    'pixel_border': """    cells = {(i, j) for i, row in enumerate(rows) for j, c in enumerate(row) if c == '#'}
    return sum(neighbour not in cells for i, j in cells
               for neighbour in [(i-1,j), (i+1,j), (i,j-1), (i,j+1)])""",

    'lock_depth': """    owner = depth = 0
    for e in events:
        if e > 0 and owner in (0, e):
            owner = e
            depth += 1
        elif owner and e == -owner:
            depth -= 1
            if not depth:
                owner = 0
    return [owner, depth]""",

    'field_rows': """    out = []
    for line in lines:
        if '=' in line:
            k, v = line.split('=', 1)
            k = k.strip()
            if k and not k.startswith('#'):
                out.append([k, v.strip()])
    return out""",

    'dispatch_wait': """    waits = []
    free = 0
    for arrival in arrivals:
        start = max(free, arrival)
        waits.append(start - arrival)
        free = start + duration
    return waits""",

    'trace_columns': """    width = max((len(x) for x in lines), default=0)
    return [''.join(x[i] if i < len(x) else '.' for x in lines) for i in range(width)]""",
}


def helper_inputs(item, caller_args):
    if 'newest_first' in item.caller:
        rows, *rest = caller_args
        return [rows[::-1], *rest]
    head, tail, *rest = caller_args
    return [head + tail, *rest]


class Repairs(unittest.TestCase):
    def test_fresh_cases_and_hidden_input_separation(self):
        from jetson.ista96.repairs import CASES as prior96
        from quality.repair62.cases import CASES as prior62
        self.assertEqual((len(DEV), len(HOLDOUT)), (6, 8))
        names = {c.name for c in DEV + HOLDOUT}
        self.assertEqual(len(names), 14)
        self.assertEqual(names, set(REFERENCES))
        self.assertTrue(names.isdisjoint(c.name for c in [*prior62, *prior96]))
        for c in DEV + HOLDOUT:
            with self.subTest(case=c.id):
                unit = {json.dumps(args) for args, _ in c.checks}
                callers = {json.dumps(helper_inputs(c, args)) for args, _ in c.caller_checks}
                self.assertEqual(len(unit), len(c.checks))
                self.assertEqual(len(callers), len(c.caller_checks))
                self.assertGreater(len(unit), 180)
                self.assertGreater(len(callers), 60)
                self.assertTrue(unit.isdisjoint(callers))
                self.assertNotIn(json.dumps(helper_inputs(c, c.example[0])), unit | callers)

    def test_prompt_exposes_only_example(self):
        from dataclasses import replace
        for c in DEV + HOLDOUT:
            with self.subTest(case=c.id):
                self.assertEqual(c.prompt, replace(c, checks=[], caller_checks=[]).prompt)
                self.assertEqual(c.prompt.count('Checked example:'), 1)
                self.assertEqual(c.prompt.count(c.broken), 1)
                self.assertIn(c.caller, c.prompt)
                self.assertNotIn(REFERENCES[c.id], c.prompt)
                self.assertLess(len(c.prompt), 1300)
                ast.parse(c.broken)
                ast.parse(c.caller)

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Requires the macOS restricted worker')
    def test_reference_and_existing_sources(self):
        for c in DEV + HOLDOUT:
            with self.subTest(case=c.id):
                src = c.signature + '\n' + REFERENCES[c.id]
                result = check(c, dict(finish='stop', answer=f'```python\n{src}\n```'))
                self.assertEqual(result['delivery'], 'fenced')
                self.assertTrue(result['example'])
                self.assertTrue(result['solved'], result)
                self.assertEqual(result['unit'], {'pass': len(c.checks)})
                self.assertEqual(result['caller'], {'pass': len(c.caller_checks)})
                broken = check(c, dict(finish='stop', answer=c.broken))
                self.assertEqual(broken['delivery'], 'plain')
                self.assertFalse(broken['solved'])
                self.assertFalse(broken['example'])
                for scope in ('unit', 'caller'):
                    self.assertEqual(set(broken[scope]), {'pass', 'wrong'}, broken)
