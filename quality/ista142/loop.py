"""One private, time-limited resident ISTA prompt experiment. No proposal execution."""
import json
import os
from pathlib import Path
import random
import re
import signal
import sys
import time

RULES = {
    1: 'Start x=4. For each n set x=(x*3+n)%17, then if x>=9 subtract 5 once. '
       'Return the first 1-based index where the listed post-step trace is wrong, or 0 if correct.',
    2: 'Count integers in range(start, stop, step) for which (x+2)%5 is 0 or 1. '
       'Use Python semantics. Each row gives start, stop, step.',
    3: 'Start an empty cache holding three distinct letters in least to most recent order. '
       'Accessing a present letter moves it to most recent. On a miss insert it as most recent, '
       'evicting the least recent if full. Return the number of evictions.',
    4: 'A caller starts s=0. For each n set s=2*s+helper(n), stopping immediately if s>=24. '
       'Old helper returns n%6. New helper returns max(0,n-2). Return new final s minus old final s.',
    5: 'Choose the only patch matching all observed input and output pairs in each row. '
       'Return its 1-based position. Each option [a,b,c] implements ((a*x+b)%11)+c.'
}


CALLER_CHALLENGE = (
    'Run the caller twice independently on each row, starting s=0 each time. '
    'For each n set s=(3*s+helper(n))%47, stopping immediately if s>=40 or the row ends. '
    'Old helper returns n%6 using Python modulo. New helper returns max(0,n-2). '
    'Return new final s minus old final s.'
)


def bank(goal, split, challenge=False):
    if challenge and goal == 5:
        # All options pass the first check. Distinct slopes and distinct
        # input residues make the remaining examples decisive.
        rng = random.Random(142500 + split)
        rows, answers = [], []
        for _ in range(8):
            x, y, z = rng.sample(range(-22, -11), 3)
            first = rng.randrange(3, 11)
            options = []
            for a in rng.sample(range(1, 11), 5):
                c = rng.randrange(4)
                options.append([a, (first-c-a*x) % 11, c])
            answer = rng.randint(1, 5)
            a, b, c = options[answer-1]
            pairs = [[t, (a*t+b) % 11+c] for t in (x, y, z+33)]
            rows.append(dict(pairs=pairs, options=options))
            answers.append(answer)
        return rows, answers
    if challenge:
        if goal != 4:
            raise ValueError('Only the caller and patch tasks have an additional batch.')
        rng = random.Random(142400 + split)
        rows = [[rng.randrange(-6, 14) for _ in range(14)] for _ in range(8)]

        def trace(row, new):
            state = 0
            for n in row:
                delta = max(0, n-2) if new else n % 6
                state = (3*state + delta) % 47
                if state >= 40:
                    break
            return state

        return rows, [trace(row, True) - trace(row, False) for row in rows]
    rng = random.Random(142000 + 10*goal + split)
    rows, answers = [], []
    for i in range(8):
        nums = [rng.randrange(-6, 14) for _ in range(10)]
        if goal == 1:
            trace, x = [], 4
            for n in nums:
                x = (3*x+n) % 17
                if x >= 9:
                    x -= 5
                trace.append(x)
            answer = rng.randint(3, 10) if i % 4 != split else 0
            if answer:
                trace[answer-1] = (trace[answer-1]+1) % 12
            row = dict(inputs=nums, trace=trace)
        elif goal == 2:
            a = rng.randrange(-60, 60)
            step = rng.choice([-7, -4, -3, 2, 3, 6])
            row = [a, a+step*rng.randint(10, 37)+rng.choice([-1, 0, 1]), step]
            answer = sum((x+2) % 5 < 2 for x in range(*row))
        elif goal == 3:
            row = ''.join(rng.choices('ABCDE', k=20))
            cache, answer = [], 0
            for ch in row:
                if ch in cache:
                    cache.remove(ch)
                elif len(cache) == 3:
                    cache.pop(0)
                    answer += 1
                cache.append(ch)
        elif goal == 4:
            def run(helper):
                s = 0
                for n in nums:
                    s = 2*s + helper(n)
                    if s >= 24:
                        break
                return s
            row = nums
            answer = run(lambda n: max(0, n-2)) - run(lambda n: n % 6)
        else:
            # Distinct slopes cannot agree at two distinct residues.
            options = [[a, rng.randrange(11), rng.randrange(4)] for a in rng.sample(range(1, 11), 5)]
            answer = rng.randint(1, 5)
            a, b, c = options[answer-1]
            row = dict(pairs=[[x, (a*x+b) % 11+c] for x in rng.sample(range(11), 3)], options=options)
        rows.append(row)
        answers.append(answer)
    return rows, answers


def grade(reply, answers):
    try:
        values = json.loads(reply)
    except (ValueError, RecursionError):
        if not reply.strip():
            return None, 'empty'
        return None, 'fenced' if reply.strip().startswith('```') else 'invalid JSON'
    if type(values) != list:
        return None, 'not array'
    if len(values) != len(answers):
        return None, 'wrong length'
    if any(type(v) != int for v in values):
        return None, 'non-integer'
    return [i+1 for i, (v, a) in enumerate(zip(values, answers)) if v == a], 'valid'


def score(reply, answers):
    return grade(reply, answers)[0]


def improves(old, new):
    return old is not None and new is not None and set(old) < set(new)


def connect():
    base = Path.home()/'.local/share'
    addon = (base/'ga1a-ista/current').resolve()
    sys.path.insert(0, str(base/'ga1a-os/current'))
    import ga1a_os
    ga1a_os.__path__.insert(0, str(addon/'ga1a_os'))
    sys.path.insert(0, str(addon))
    from ga1a_os import ista_resident as resident
    resident.s.verify_files(resident.engine)
    resident.attach()
    info = resident.probe()
    if resident.s.ista_limits(32768, 'ultra') != (8192, 9216):
        raise RuntimeError('Unexpected Ultra limits')

    def ask(prompt):
        if resident.s.other_terminal() or resident.probe()['model_pid'] != info['model_pid']:
            raise RuntimeError('Busy or changed owner')
        body = dict(model='ista32', ga1a_thinking='ultra', max_tokens=9216,
                    messages=[dict(role='user', content=prompt)])
        data = b''.join(resident.terminal.request(info, '/chat/completions', body))
        choice = json.loads(data)['choices'][0]
        return choice['message']['content'], choice['finish_reason']
    return ask


def experiment(goal, ask, log, remaining):
    challenge = False
    rule = RULES[goal]

    def call(stage, prompt, expected=None):
        start = time.monotonic()
        reply, stop = ask(prompt)
        valid = stop == 'stop'
        hits, delivery = grade(reply, expected) if expected and valid else (None, None)
        log(stage=stage, seconds=round(time.monotonic()-start, 2), stop=stop, hits=hits,
            delivery=delivery, characters=len(reply))
        return (reply if valid else ''), hits

    def solve(split, hint, stage):
        rows, expected = bank(goal, split, challenge)
        prompt = (rule + '\nTreat rows independently. Return only a JSON array of eight '
                  'integers in row order.\n' + json.dumps(rows))
        if hint:
            prompt += '\nMethod suggestion: ' + hint
        prompt += ('\nYour entire final answer must be one bare JSON array of eight integers. '
                   'Start with [ and end with ]. No Markdown, code fences or explanation.')
        return call(stage, prompt, expected)

    reply, baseline = solve(0, '', 'control')
    if goal in (4, 5) and baseline == list(range(1, 9)) and remaining() >= 1800:
        log(primary='ceiling', next_batch='caller challenge' if goal == 4 else 'patch challenge')
        challenge = True
        rule = CALLER_CHALLENGE if goal == 4 else RULES[5] + ' Use Python modulo.'
        reply, baseline = solve(0, '', 'challenge_control')
    if baseline is not None and len(baseline) == 8:
        log(result='ceiling')
        return
    rows, answers = bank(goal, 0, challenge)
    best, hint, history = baseline or [], '', []
    failures = []
    for i in range(1, 21):
        if remaining() < (1280 if hint else 560) or len(best) == 8:
            break
        proposal, _ = call(f'revise{i}', rule + '\nDevelopment rows: ' + json.dumps(rows)
                           + '\nControl output: ' + reply[:150] + '\nCorrect: ' + json.dumps(answers)
                           + '\nBest method: ' + hint + '\nRecent attempts and correct row numbers: '
                           + json.dumps(history[-4:]) + f'\nAttempt {i}. Recent rejection reasons: '
                           + json.dumps(failures[-3:]) + '\nImprove your own solving method based on errors. '
                           'Give one new reusable plain English instruction under two hundred characters. '
                           'No digits, examples, answers, formatting or tools. Output only that instruction.')
        proposal = proposal.strip()
        reason = None
        if not 6 <= len(proposal) <= 200:
            reason = 'Use six to two hundred characters.'
        elif not re.fullmatch(r"[A-Za-z][A-Za-z ,.'():;/-]{5,199}", proposal):
            reason = 'Start with a letter and use only English words and simple punctuation.'
        elif proposal in [h[0] for h in history]:
            reason = 'Duplicate method. Try a different approach.'
        if reason:
            failures.append(reason)
            log(rejected=i, reason=reason)
            continue
        output, hits = solve(0, proposal, f'test{i}')
        history.append((proposal, hits, output[:100]))
        if improves(best, hits):
            best, hint = hits, proposal
            log(leader=i, method=hint)
    if baseline is None:
        log(result='invalid control, diagnostic only')
        return
    if not hint:
        log(result='no development gain')
        return
    for split in (1, 2):
        scores = {}
        for arm in (['base', 'candidate'] if split == 1 else ['candidate', 'base']):
            _, scores[arm] = solve(split, hint if arm == 'candidate' else '', f'{arm}{split}')
        if not improves(scores['base'], scores['candidate']):
            log(result='confirmation failed', split=split)
            return
    log(result='review required', method=hint)


def main(goal):
    start = time.monotonic()
    def log(**fields):
        # The resident guard truncates hourly. Keep only point samples with events.
        try:
            path = Path('/run/user')/str(os.getuid())/'ga1a-ista/monitor.csv'
            stamp, _, _, _, peak, ram = path.read_text().splitlines()[-1].split(',')
            fields.update(sample=stamp, max_C=float(peak), available_MiB=int(ram))
        except (OSError, ValueError, IndexError):
            pass
        print(json.dumps(dict(elapsed=round(time.monotonic()-start, 1), **fields)), flush=True)
    def timeout(*_):
        raise TimeoutError
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(3600)
    log(goal=goal, mode='ultra', started=int(time.time()))
    try:
        experiment(goal, connect(), log, lambda: 3600-(time.monotonic()-start))
    except Exception as exc:
        log(aborted=type(exc).__name__)
        raise SystemExit(1)


if __name__ == '__main__':
    main(int(sys.argv[1]))
