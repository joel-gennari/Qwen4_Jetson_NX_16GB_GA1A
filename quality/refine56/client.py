"""Measure synthetic history selection and independent repair workflows in isolation."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time

if __package__:
    from quality.switch55 import client as prior
    from . import tasks
else:
    import switch55 as prior
    import tasks

slot = prior.slot
require = slot.require
CASES = ((4, 271, 608, 3, 1), (3, 413, 562, 1, 2),
         (8, 951, 384, 4, 3), (5, 637, 725, 3, 4))
STEPS = ('initial', 'direct', 'side', 'follow', 'main_return', 'side_return', 'combined')
LABELS = ('none', 'main', 'side', 'both', 'ask')


def prompts(case, fit):
    version, low, high, red, blue = CASES[case]
    code = ''.join(f'def metric_{n}(x):\n    return (x + {n}) % 97\n\n'
                   for n in range(820 if case else 8))
    first = f'Project release {version}. File bounds.py\nLOW = {low}'
    last = f'HIGH = {high}'
    main = fit(first + '\n' + code + '# Padding:', '\n' + last + '\nReply with digit 7 only.',
               25000 if case else 1024)
    count = f'The new stock sheet has {red} red trays and {blue} blue trays.'
    side = fit(count + ' Ignore padding:', '\nHow many trays in total? Give one digit.', 800)
    return [(main, 7), ('What release did we choose? Give one digit.', version),
            (side, red + blue), ('How many were blue? Give one digit.', blue),
            ('Give LOW and HIGH in order. Only a JSON array of two integers.', [low, high]),
            ('How many trays of each colour, red then blue? Only a JSON array of two integers.',
             [red, blue]),
            ('Use both tasks. Give HIGH then the red tray count. Only a JSON array of two integers.',
             [high, red])], (first, last, count)


def classify(records, question):
    return ('Which prior evidence is needed for the last request? Reply with one digit only. '
            '0 = independent, 1 = main record only, 2 = stock sheet only, '
            '3 = both or need full history, 4 = ambiguous, ask user.\n' +
            '\n'.join(name + ': ' + text for name, text in records.items()) +
            '\nRequest: ' + question)


def select(messages, records, query, *, stale=False, ambiguous=False):
    """Only for this synthetic fixture. Keep both messages in every selected pair."""
    if stale or not records or any(
            i < 0 or i+1 >= len(messages)-1 or not parts or
            any(not text or text not in messages[i]['content'] for text in parts)
            for i, parts in records.values()):
        return messages, 'fallback'
    if ambiguous:
        return messages, 'ask'
    vote = query(classify({k: '\n'.join(v) for k, (_, v) in records.items()}, messages[-1]['content']))
    if vote not in tuple(map(str, range(len(LABELS)))):
        return messages, 'fallback'
    label = LABELS[int(vote)]
    if label in ('both', 'ask'):
        return messages, label
    if label == 'none':
        return messages[-1:], label
    if label not in records:
        return messages, 'fallback'
    index, excerpt = records[label]
    return [slot.turn('user', '\n'.join(excerpt)), messages[index+1], messages[-1]], label


class Trial(prior.Trial):
    def call(self, messages, limit, calls, cache=False):
        ids = self.tokens(messages, limit)
        require(len(ids)+limit <= 32768, 'context overflow')
        self.idle()
        offset = self.log.stat().st_size
        start = time.monotonic()
        with self.open('v1/chat/completions', slot.payload(messages, limit, cache)) as stream:
            row, text = slot.stream_result(stream, start)
        del row['answer_sha256']
        require(row['fresh'] + row['reused'] == len(ids), 'token count mismatch')
        require(cache or not row['reused'], 'unexpected cache reuse')
        require(re.findall(rb'qwen4_route=(\w+)', slot.changes(self.log, offset)) ==
                [b'coding'], 'route mismatch')
        require(row['finish'] in ('length', 'stop') and row['generated'] <= limit, 'finish')
        if limit == 1:
            require(row['finish'] == 'length' and row['generated'] == 1, 'digit budget')
        calls.append(row)
        return text

    def turn(self, messages, records, arm, target, expected, cache, previous=None):
        calls = []
        started = time.monotonic()
        def query(prompt):
            return self.call([slot.turn('user', prompt)], 1, calls, cache)
        if not target:
            view, choice = messages, 'direct'
        elif previous is not None:
            view, choice = previous + messages[-2:], 'continue'
        elif arm == 'model':
            view, choice = select(messages, records, query)
        else:
            view, choice = messages, 'both'
        row = dict(calls=calls, choice=choice)
        if target and previous is None:
            row.update(correct_route=choice == target,
                       retained=choice in (target, 'both', 'fallback') or target == 'none')
        if choice == 'ask':
            answer = 'Which record do you mean?'
            row.update(grade='clarify', first_s=time.monotonic()-started)
        else:
            answer = self.call(view, 1 if type(expected) is int else 48, calls, cache)
            row.update(grade=prior.grade(answer, calls[-1], expected),
                       first_s=time.monotonic()-started-calls[-1]['wall_s']+calls[-1]['first_s'])
        view = list(view)
        messages.append(slot.turn('assistant', answer))
        row.update(step_s=time.monotonic()-started)
        return row, view

    def sequence(self, case, arm, pair):
        pairs, (first, last, count) = pair
        steps, records, messages = {}, {}, []
        begin = time.monotonic()
        for i, ((question, expected), name) in enumerate(zip(pairs, STEPS)):
            if i == 2:
                detour = time.monotonic()
            messages.append(slot.turn('user', question))
            if i == 2:
                records['main'] = (0, (first, last))
            if i == 4:
                records['side'] = (4, (count,))
            target = (None, None, 'none', 'side', 'main', 'side', None)[i]
            row, view = self.turn(messages, records, arm, target, expected, bool(i),
                                  previous=view if i == 3 else None)
            steps[name] = row
            if i >= 2:
                row['detour_s'] = time.monotonic()-detour
        run = dict(case=case, arm=arm, steps=steps, total_s=time.monotonic()-begin,
                   detour_s=row['detour_s'])
        self.report['runs'].append(run)
        print('Completed', case, arm, flush=True, file=sys.stderr)
        return run

    def run(self, smoke_only):
        self.report = dict(ok=False, smoke_passed=False, runs=[])
        self.idle()
        slot.telemetry(self.root)
        for case in range(1 if smoke_only else len(CASES)):
            pair = prompts(case, self.fit_text)
            for arm in (('local','model') if case % 2 else ('model','local')):
                run = self.sequence(case, arm, pair)
                if case == 0 and arm == 'local':
                    require(all(step['grade']=='pass' for step in run['steps'].values()),
                            'smoke control failed')
            if case == 0:
                self.report['smoke_passed'] = True
        if not smoke_only:
            self.report.update(tasks.evaluate(self))
        self.idle()
        self.report.update(ok=True, guard=slot.telemetry(self.root))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    lab = Trial(args.root)
    try:
        parent = Path(f'/proc/{os.getppid()}/cmdline').read_bytes().split(b'\0')
        require(parent[1:3] == [b'-B', os.fsencode(args.root/'worker.py')], 'use guarded launcher')
        lab.run(args.smoke)
    except Exception as error:
        lab.report.update(ok=False, error=str(error) if isinstance(error, slot.Rejected)
                          else type(error).__name__)
    print(json.dumps(lab.report, allow_nan=False), flush=True)
    return 0 if lab.report['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
