"""Handwritten implementations and independent defect checks for paired module repairs."""
import ast
import inspect
import json
import textwrap
import unittest
from functools import partial


class Fixed:
    def lost_charge(changes, cap):
        stored = lost = 0
        for change in changes:
            stored += change
            lost += max(0, stored - cap)
            stored = max(0, min(stored, cap))
        return lost

    def makeup_time(lost, rates):
        if not lost:
            return 0
        for i, rate in enumerate(rates):
            lost -= max(0, rate - 1)
            if lost <= 0:
                return i + 1
        return -1

    def receipt_value(entries):
        saved = 0
        pending = []
        for x in entries:
            if x == 0:
                saved += sum(pending)
                pending = []
            elif x < 0:
                if pending:
                    pending.pop()
            else:
                pending.append(x)
        return saved + sum(pending)

    def apply_coupons(value, coupons):
        for threshold, discount in coupons:
            if value >= threshold:
                value = max(0, value - discount)
        return value

    def machine_finish(jobs, setup):
        current = 0
        previous = ''
        for kind, ready, duration in jobs:
            current = max(current, ready)
            if previous and previous != kind:
                current += setup
            previous = kind
            current += duration
        return current

    def collection_time(finish, slots):
        possible = [max(finish, start) for start, end in slots if max(start, finish) < end]
        return min(possible, default=-1)

    def alarm_minutes(events):
        opened = set()
        count = 0
        for event in events:
            if event == '*':
                opened.clear()
            elif event.startswith('+'):
                opened.add(event[1:])
            elif event.startswith('-'):
                opened.discard(event[1:])
            if len(opened) >= 2:
                count += 1
        return count

    def message_count(minutes, waits):
        count = 0
        for wait in waits:
            if wait > 0:
                if wait > minutes:
                    break
                minutes -= wait
                count += 1
        return count

    def reduce_chain(text):
        stack = []
        for ch in text:
            if stack and stack[-1].lower() == ch.lower() and stack[-1] != ch:
                stack.pop()
            else:
                stack.append(ch)
        return ''.join(stack)

    def chain_points(chain, bonuses):
        score = 0
        previous = ''
        for ch in chain:
            score += (2 if previous == ch else 1) * bonuses.get(ch.lower(), 1)
            previous = ch
        return score

    def pointer(turns, size, blocked):
        pos = 0
        for n in turns:
            step = 1 if n > 0 else -1
            for _ in range(abs(n)):
                pos = (pos + step) % size
                while pos in blocked:
                    pos = (pos + step) % size
        return pos

    def prize_value(pos, cells):
        seen = set()
        while pos not in seen:
            seen.add(pos)
            x = cells[pos]
            if x >= 0:
                return x
            pos = -x - 1
        return -1

    def last_field(line):
        value = ''
        escaped = False
        for ch in line:
            if escaped:
                value += ch
                escaped = False
            elif ch == '~':
                escaped = True
            elif ch == '|':
                value = ''
            else:
                value += ch
        return value + ('~' if escaped else '')

    def mark_words(text, labels):
        result = ''
        for word in text.split():
            result += labels.get(word.lower(), '?')
        return result

    def register_value(ops, bits):
        mask = (1 << bits)-1
        value = 0
        for op, n in ops:
            if op == 'xor':
                value ^= n
            elif op == 'add':
                value += n
            else:
                n %= bits
                value = (value << n) | (value >> (bits - n))
            value &= mask
        return value

    def longest_ones(value, bits):
        run = best = 0
        for i in range(2*bits):
            run = run+1 if (value >> (i % bits)) & 1 else 0
            best = max(best, run)
        return min(best, bits)

    def bath_total(log):
        a = b = total = 0
        for ch in log:
            if ch == 'A':
                a = 1-a
            if ch == 'B':
                b = 1-b
            total += 2*a + 3*b if a+b < 2 else 4
        return total

    def drain_time(litres, speeds):
        if litres == 0:
            return 0
        previous = 0
        for i, speed in enumerate(speeds):
            litres -= min(previous, speed)
            if litres <= 0:
                return i+1
            previous = speed
        return -1

    def challenge_score(results):
        last = 0
        total = 0
        for x in results:
            if x < 0:
                last = 0
            elif x > 0:
                total += x + min(last,x)
                last = x
        return total

    def claim_prizes(points, costs):
        count = 0
        for i, cost in enumerate(costs):
            price = max(1,cost-count)
            if points >= price:
                count += 1
                points -= price
        return count

    def session_peak(events, gap):
        last = {}
        best = 0
        for t, user in events:
            last[user] = t
            best = max(best, sum(t-u < gap for u in last.values()))
        return best

    def worker_count(load, workers):
        capacity = 0
        count = 0
        for speed in workers:
            if capacity >= load:
                break
            if speed > count:
                capacity += speed - count
                count += 1
        return count if capacity >= load else -1

    def podium(log):
        scores = {}
        for team, change in log:
            if change == 0:
                scores.pop(team, None)
            else:
                scores[team] = scores.get(team,0) + change
        return max(scores, key=scores.get) if scores else ''

    def announcer(winner, aliases):
        seen = set()
        while winner and winner in aliases:
            if winner in seen:
                return '?'
            seen.add(winner)
            winner = aliases[winner]
        return winner or '-'

    def scan_count(commands, limit):
        pos = 0
        seen = {0}
        for move in commands:
            dest = pos + move
            if 0 <= dest <= limit:
                seen.add(dest)
                pos = dest
        return len(seen)

    def stack_height(count, layers):
        used = height = 0
        for height_limit, slots in layers:
            if count <= 0:
                break
            if slots > 0:
                height += height_limit
                count -= slots
                used += 1
        return height + used - 1 if count <= 0 else -1

    def listened(commands, length):
        pos = 0
        played = set()
        for n in commands:
            dest = min(length,max(0,pos+n))
            if n > 0:
                played.update(range(pos,dest))
            pos = dest
        return len(played)

    def unlocked(seconds, chapters):
        total = count = 0
        for duration in chapters:
            if duration > 0:
                if total + (duration+1)//2 > seconds:
                    break
                count += 1
                total += duration
        return count

    def match_total(turns):
        score = 0
        for turn in turns:
            if score + turn <= 21:
                score += turn
            else:
                score = 0
            if score == 21:
                break
        return score

    def prize_round(score, targets):
        champion = -1
        best = -1
        for i, x in enumerate(targets):
            if best <= x <= score and x >= 0:
                champion, best = i,x
        return champion

    def encode_tag(tag, pairs):
        output = ''
        for ch in tag:
            for old,new in pairs:
                if old == ch:
                    ch = new
                    break
            if not output or output[-1] != ch:
                output += ch
        return output

    def longest_group(code, groups):
        previous = -1
        best = run = 0
        for c in code:
            group = next((i for i,s in enumerate(groups) if c in s),-1)
            if group < 0:
                run = 0
            else:
                run = run+1 if previous == group else 1
            best = max(best,run)
            previous = group
        return best


class Broken:
    def lost_charge(changes, cap):
        return max(0, sum(changes)-cap)

    def makeup_time(lost, rates):
        return next((i+1 for i,r in enumerate(rates) if r >= lost), -1) if lost else 0

    def receipt_value(entries):
        return sum(x for x in entries if x > 0)

    def apply_coupons(value, coupons):
        return max(0,value-sum(d for t,d in coupons if t <= value))

    def machine_finish(jobs, setup):
        return sum(d for k,r,d in jobs)

    def collection_time(finish, slots):
        return min((a for a,b in slots if a >= finish),default=-1)

    def alarm_minutes(events):
        return sum(x.startswith('+') for x in events)

    def message_count(minutes, waits):
        return sum(0 < w <= minutes for w in waits)

    def reduce_chain(text):
        return text

    def chain_points(chain, bonuses):
        return sum(bonuses.get(c.lower(),1) for c in chain)

    def pointer(turns, size, blocked):
        return sum(turns) % size

    def prize_value(pos, cells):
        return cells[pos]

    def last_field(line):
        return line.split('|')[-1]

    def mark_words(text, labels):
        return ''.join(labels.get(w, '?') for w in text.split())

    def register_value(ops, bits):
        return sum(n for op,n in ops) % (1 << bits)

    def longest_ones(value, bits):
        return value.bit_count()

    def bath_total(log):
        return 2*log.count('A') + 3*log.count('B')

    def drain_time(litres, speeds):
        return next((i+1 for i,n in enumerate(speeds) if sum(speeds[:i+1])>=litres),-1) if litres else 0

    def challenge_score(results):
        return sum(x for x in results if x > 0)

    def claim_prizes(points, costs):
        return sum(x<=points for x in costs)

    def session_peak(events, gap):
        return len(set(u for t,u in events))

    def worker_count(load, workers):
        return next((i+1 for i,x in enumerate(workers) if sum(workers[:i+1])>=load),-1) if load else 0

    def podium(log):
        return max((k for k,v in log),default='')

    def announcer(winner, aliases):
        return aliases.get(winner,winner)

    def scan_count(commands, limit):
        return len(set([0]+[sum(commands[:i+1]) for i in range(len(commands))]))

    def stack_height(count, layers):
        return sum(h for h,n in layers[:count])

    def listened(commands, length):
        return sum(n for n in commands if n > 0)

    def unlocked(seconds, chapters):
        return sum(0 < d <= seconds for d in chapters)

    def match_total(turns):
        return sum(turns) % 22

    def prize_round(score, targets):
        return next((i for i,t in enumerate(targets) if t <= score),-1)

    def encode_tag(tag, pairs):
        return ''.join(dict(pairs).get(c,c) for c in tag)

    def longest_group(code, groups):
        return sum(any(c in g for g in groups) for c in code)


class Caller:
    def battery_service(lost_charge, makeup_time, changes, cap, rates):
        return makeup_time(lost_charge(changes, cap), rates)

    def till_undo(receipt_value, apply_coupons, entries, coupons):
        return apply_coupons(receipt_value(entries), coupons)

    def press_pickup(machine_finish, collection_time, jobs, setup, slots):
        return collection_time(machine_finish(jobs, setup), slots)

    def incident_digest(alarm_minutes, message_count, events, waits):
        return message_count(alarm_minutes(events), waits)

    def polymer_cost(reduce_chain, chain_points, text, bonuses):
        return chain_points(reduce_chain(text), bonuses)

    def dial_reward(pointer, prize_value, turns, size, blocked, cells):
        return prize_value(pointer(turns, size, blocked), cells)

    def escaped_labels(last_field, mark_words, line, labels):
        return mark_words(last_field(line), labels)

    def signal_readout(register_value, longest_ones, ops, bits):
        return longest_ones(register_value(ops, bits), bits)

    def bath_cycle(bath_total, drain_time, log, speeds):
        return drain_time(bath_total(log), speeds)

    def quest_store(challenge_score, claim_prizes, results, costs):
        return claim_prizes(challenge_score(results), costs)

    def viewer_capacity(session_peak, worker_count, events, gap, workers):
        return worker_count(session_peak(events, gap), workers)

    def team_alias(podium, announcer, log, aliases):
        return announcer(podium(log), aliases)

    def scan_rack(scan_count, stack_height, commands, limit, layers):
        return stack_height(scan_count(commands, limit), layers)

    def lecture_unlock(listened, unlocked, commands, length, chapters):
        return unlocked(listened(commands, length), chapters)

    def match_payout(match_total, prize_round, turns, targets):
        return prize_round(match_total(turns), targets)

    def tag_groups(encode_tag, longest_group, tag, pairs, groups):
        return longest_group(encode_tag(tag, pairs), groups)
class ReasoningTests(unittest.TestCase):
    def signature(self, fn, params, expression):
        self.assertEqual(str(inspect.signature(fn)), f'({params})')
        node = ast.parse(textwrap.dedent(inspect.getsource(fn))).body[0]
        self.assertEqual(len(node.body), 1)
        self.assertEqual(ast.dump(node.body[0].value), ast.dump(ast.parse(expression, mode='eval').body))

    def cases(self, examples, hidden, good, broken):
        self.assertEqual(len(examples), 2)
        self.assertGreaterEqual(len(hidden), 5)
        distinct = set()
        for cases in [examples, hidden]:
            counts = [0]*len(broken)
            for args, expected in cases:
                before = json.dumps(args, allow_nan=False)
                self.assertEqual(json.loads(before), args)
                self.assertNotIn(before, distinct)
                distinct.add(before)
                self.assertIn(type(expected), (str, int, bool))
                result = good(*args)
                self.assertIs(type(result), type(expected))
                self.assertEqual(result, expected)
                for i, bad in enumerate(broken):
                    actual = bad(*args)
                    self.assertIs(type(actual), type(expected))
                    counts[i] += actual != expected
                self.assertEqual(before, json.dumps(args))
            self.assertTrue(all(counts), counts)
            if cases is examples:
                self.assertEqual(counts, [2]*len(broken))
            if cases is hidden:
                self.assertTrue(all(n < len(cases) for n in counts), counts)

    def test_reasoning(self):
        from quality.round19.reasoning import TASKS
        self.assertEqual(len(TASKS), 16)
        self.assertEqual(len({task[0] for task in TASKS}), 16)
        self.assertEqual(len({f[0] for task in TASKS for f in task[2:4]}), 32)
        for project, issue, a, b, caller in TASKS:
            for name, params, spec, defect, examples, hidden in [a, b]:
                with self.subTest(project=project, name=name):
                    self.assertTrue(issue and spec)
                    good, bad = getattr(Fixed,name), getattr(Broken,name)
                    self.assertEqual(str(inspect.signature(good)), f'({params})')
                    self.signature(bad,params,defect)
                    self.cases(examples, hidden, good, [bad])
            with self.subTest(project=project):
                run = getattr(Caller,project)
                self.signature(run, f'{a[0]}, {b[0]}, {caller[0]}', caller[1])
                fa, fb = getattr(Fixed,a[0]), getattr(Fixed,b[0])
                da, db = getattr(Broken,a[0]), getattr(Broken,b[0])
                self.cases(*caller[-2:],partial(run,fa,fb),
                           [partial(run,da,fb),partial(run,fa,db),partial(run,da,db)])
