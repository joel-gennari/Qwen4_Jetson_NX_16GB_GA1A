"""Cross-check the fixed expected outcomes and the two-example prompt boundary."""
import inspect
import json
import unittest

from quality.loop20.cases import TASKS
from quality.round19.assist import request


class Reference:
    def redirect_count(links, start):
        target = dict(links)
        for hops in range(len(links) + 1):
            if start not in target:
                return hops
            start = target[start]
        return -1

    def mirror_word(text):
        for size in range(len(text) // 2 * 2, 0, -2):
            for i in range(len(text) - size + 1):
                piece = text[i:i+size]
                if piece == piece[::-1]:
                    return piece
        return ""

    def last_chair(n, step):
        chairs = list(range(1, n + 1))
        while len(chairs) > 1:
            pos = (step - 1) % len(chairs)
            chairs = chairs[pos+1:] + chairs[:pos]
        return chairs[0]

    def live_cells(board):
        cells = {(i, j) for i, row in enumerate(board) for j in range(len(row))}
        live = {(i, j) for i, j in cells if board[i][j] == 'X'}
        result = 0
        for i, j in cells:
            region = sum(abs(i-x) <= 1 and abs(j-y) <= 1 for x, y in live)
            result += region == 3 or (region == 4 and (i, j) in live)
        return result

    def overtakes(start, finish):
        return sum(finish.index(a) > finish.index(b)
                   for i, a in enumerate(start) for b in start[i+1:])

    def stair_paths(height, missing):
        def ways(level, previous):
            if level > height or level in missing:
                return 0
            if level == height:
                return 1
            return ways(level+1, 1) + (ways(level+2, 2) if previous == 1 else 0)
        return ways(0, 1)

    def rotating_label(label):
        out = ""
        shift = 0
        for c in label:
            if c != '-':
                shift += 1
                c = chr((ord(c) - 97 + shift) % 26 + 97)
            out += c
        return out

    def last_delivery(arrivals, delay, cap):
        due = -1
        for i, t in enumerate(arrivals):
            if i == 0 or t >= due:
                limit = t + cap
            due = min(limit, t + delay)
        return due

    def bump_runs(text):
        while True:
            out = ""
            start = 0
            for i in range(1, len(text)+1):
                if i == len(text) or text[i] != text[start]:
                    if i - start < 3:
                        out += text[start:i]
                    start = i
            if out == text:
                return out
            text = out

    def shelf_cost(books, width):
        best = [0]
        for end in range(1, len(books)+1):
            best += [min(best[i] + max(h for w, h in books[i:end])
                         for i in range(end) if sum(w for w, h in books[i:end]) <= width)]
        return best[-1]

    def split_marker(code):
        depth = 0
        i = 0
        while i < len(code):
            if code[i] == ':' and depth == 0:
                return i
            depth += (code[i] == '[') - (code[i] == ']')
            i += 2 if code[i] == '~' else 1
        return -1

    def best_rotation(left, right):
        matches = [sum(a == b for a, b in zip(left[i:] + left[:i], right))
                   for i in range(len(left)+1)]
        return matches.index(max(matches))


class TestCases(unittest.TestCase):
    def test_fixtures(self):
        self.assertEqual(len(TASKS), 12)
        self.assertEqual(len({task[0] for task in TASKS}), 12)
        for name, params, spec, broken, visible, hidden in TASKS:
            fn = getattr(Reference, name)
            self.assertEqual(str(inspect.signature(fn)), '(' + params + ')')
            self.assertEqual(len(visible), 2)
            self.assertGreaterEqual(len(hidden), 4)
            examples = visible + hidden
            self.assertEqual(len({json.dumps(args) for args, _ in examples}), len(examples))
            for args, expected in examples:
                with self.subTest(name=name, args=args):
                    before = json.dumps(args)
                    result = fn(*args)
                    self.assertEqual(type(result), type(expected))
                    self.assertEqual(result, expected)
                    self.assertEqual(json.dumps(args), before)
            body = request(dict(name=name, parameters=params.split(', '), spec=spec, examples=visible))
            prompt = body['messages'][0]['content']
            assertions = [line for line in prompt.splitlines() if line.startswith('assert ')]
            self.assertEqual(assertions, [
                f"assert {name}({', '.join(map(repr, args))}) == {expected!r}" for args, expected in visible
            ])
            self.assertNotIn('return ' + broken, prompt)


if __name__ == '__main__':
    unittest.main()
