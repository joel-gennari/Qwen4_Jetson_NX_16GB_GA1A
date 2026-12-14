"""Switch synthetic conversations through the guarded, private Round 52 server."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import stat
from statistics import median
import sys
import time
import urllib.error

if __package__:
    from chat import history55
    from quality.snapshot52 import client as slot
else:
    import history55
    import slot52 as slot

require = slot.require
ARMS = ('full', 'selected', 'snapshot')
CASES = ((6,312,763,3,2), (8,451,627,2,3), (3,872,194,4,1), (9,536,248,5,4))
STEPS = ('initial', 'direct', 'side', 'follow', 'main_return', 'side_return')
KEPT = ((0,), (0,1,2), (4,), (4,5,6), (0,1,2,3,8), (4,5,6,7,10))


def questions(case, fit):
    build, label, limit, cups, mugs = CASES[case]
    # Most of the long input is ordinary Python. Only the trailing comment is tuned.
    source = ''.join(f'def metric_{n}(value):\n    return (value + {n}) % 101\n\n'
                     for n in range(820 if case else 8))
    main = (f'The selected build for this project is {build}. Here are two Python files.\n'
            f'config.py\nLABEL = {label}\n\nworker.py\n{source}# Padding:')
    side = (f'Side question: A packing list has {cups} cups and {mugs} mugs. '
            'Ignore padding:')
    return (
        (fit(main, f'\nLIMIT = {limit}\nAcknowledge with the digit 7 only.', 25000 if case else 1024), 7),
        ('What build did I select for this project? Reply with a single digit.', build),
        (fit(side, '\nHow many cups and mugs in total? Reply with one digit.', 800), cups+mugs),
        ('Follow-up: Double the number of mugs. Give only the digit.', mugs*2),
        ('Back to the main task: What are LABEL and LIMIT in order? '
         'Return only a JSON array of two integers.', [label,limit]),
        ('Back to the side question: How many cups and mugs were listed originally? '
         'Return only a JSON array of the two integers, cups first.', [cups,mugs]))


def view(messages, arm, index):
    if arm == 'full':
        return messages, 'full'
    result = history55.select(messages)
    expected = KEPT[index]
    require(tuple(result.indices) == expected and
            list(result.messages) == [messages[i] for i in expected], 'unexpected history view')
    route = 'side' if index in (2,3,5) else 'main'
    require(result.route == route or index < 2, 'unexpected history route')
    return list(result.messages), route


def grade(answer, row, expected):
    if type(expected) is int:
        require(row['generated']==1 and row['finish']=='length', 'wrong single-digit limit')
        return 'pass' if answer==str(expected) else 'value'
    if row['finish']=='length':
        return 'cutoff'
    require(row['finish']=='stop' and row['generated']<=48, 'unknown completion boundary')
    try:
        values = json.loads(answer)
    except ValueError:
        return 'format'
    if not isinstance(values,list) or len(values)!=2 or any(type(v) is not int for v in values):
        return 'format'
    return 'pass' if values==expected else 'value'


def prefix_matches(saved, ids):
    return len(ids)>len(saved) and ids[:len(saved)] == saved


class Trial(slot.Trial):
    def __init__(self, root, transport=slot.request):
        super().__init__(root, transport)
        self.report = dict(ok=False, smoke_passed=False, runs=[], eligible=[],
                           route='coding', seed=1, temperature=0, thinking=False,
                           digit_limit=1, return_limit=48, cache='OS page cache retained')

    def fit_text(self, before, after, size):
        pad = 0
        for _ in range(6):
            question = before + ' z'*pad + after
            count = len(self.tokens([slot.turn('user', question)]))
            if count==size:
                return question
            pad += size-count
            require(0<=pad<=size, 'padding out of range')
        raise slot.Rejected('cannot fit rendered task')

    def transfer(self, path, size, previous=None):
        # The original Round 52 helper expects an 800-token slot before restore.
        # This test also pauses a follow-up, so check its actual length at save.
        save = previous is None
        action = 'save' if save else 'restore'
        self.idle(size if save else None)
        before = self.log.stat().st_size
        start = time.monotonic()
        reply = self.read('slots/0?action='+action, dict(filename=path.name))
        elapsed = time.monotonic()-start
        count = reply.get('n_saved' if save else 'n_restored')
        length = reply.get('n_written' if save else 'n_read')
        info = path.lstat()
        require(reply.get('id_slot')==0 and reply.get('filename')==path.name and
                type(count) is int and count==size and type(length) is int and
                length==info.st_size and length>0 and stat.S_ISREG(info.st_mode) and
                info.st_uid==os.getuid() and info.st_nlink==1, 'snapshot identity mismatch')
        self.idle(size)
        logs = slot.changes(self.log,before)
        verb = b'appended' if save else b'restored'
        checks = re.findall(verb + rb' (\d+) context checkpoint\(s\)', logs)
        require(len(checks)==1 and int(checks[0])>0 and
                logs.count(verb+b' the draft state')==1, 'missing checkpoint or draft')
        server_s = reply['timings'][action+'_ms']/1000
        require(math.isfinite(server_s) and server_s>=0, 'invalid snapshot timings')
        record = dict(tokens=size, bytes=length, checkpoints=int(checks[0]),
                      wall_s=elapsed, server_s=server_s)
        if not save:
            require(all(previous[k]==record[k] for k in ('bytes','tokens','checkpoints')),
                    'incomplete restore')
        return record

    def generate(self, messages, ids, limit, reuse, expected):
        self.idle()
        before = self.log.stat().st_size
        data = slot.payload(messages,limit,reuse)
        start = time.monotonic()
        with self.open('v1/chat/completions',data) as stream:
            row, answer = slot.stream_result(stream,start)
        del row['answer_sha256']
        require(row['fresh']+row['reused']==len(ids), 'prompt count mismatch')
        if not reuse:
            require(row['reused']==0, 'unexpected cache hit')
        self.idle(len(ids) if limit==1 else None)
        routes = re.findall(rb'qwen4_route=(\w+)',slot.changes(self.log,before))
        require(routes==[b'coding'], 'unexpected inference route')
        row['grade'] = grade(answer,row,expected)
        return row, answer, start

    def sequence(self, case, arm, pairs):
        # A new namespace for each arm. One pinned process, template, model and session.
        snapshots = {}
        messages = []
        active = None
        prior = []
        run = dict(case=case, arm=arm, steps={}, saves={}, restores={}, fallbacks=0)
        self.report['runs'].append(run)
        sample = slot.telemetry(self.root)['samples']
        start = time.monotonic()
        for i,(question,expected) in enumerate(pairs):
            step = STEPS[i]
            self.report['phase'] = step
            begin = time.monotonic()
            if i==2:
                detour = begin
            messages.append(slot.turn('user',question))
            kept, route = view(messages,arm,i)
            limit = 1 if i<4 else 48
            ids = self.tokens(kept,limit)
            require(len(ids)+limit<=32768, 'context overflow')
            reuse = active==route
            if arm=='snapshot' and active and not reuse:
                # Only the one-token exchanges leave a known exact prompt in the slot.
                if i<=4:
                    path = self.slots/(active+'.bin')
                    require(not os.path.lexists(path), 'existing slot file')
                    info = self.transfer(path,len(prior))
                    run['saves'][active] = info
                    snapshots[active] = (path,prior,info,path.lstat())
                if route in snapshots:
                    path, saved, info, original = snapshots.pop(route)
                    try:
                        require(prefix_matches(saved,ids), 'prefix mismatch')
                        require(os.path.samestat(path.lstat(),original) and
                                path.lstat().st_size==info['bytes'], 'snapshot replaced')
                        run['restores'][route] = self.transfer(path,len(saved),info)
                        prior = saved
                        reuse = True
                    except (slot.Rejected, urllib.error.HTTPError, FileNotFoundError):
                        # Never continue on an uncertain cache. Replay the retained transcript.
                        run['fallbacks'] += 1
                        self.idle()
                    finally:
                        if path.exists() and os.path.samestat(path.lstat(),original):
                            path.unlink()
            if reuse:
                require(prefix_matches(prior,ids), 'continuation prefix changed')
            overhead = time.monotonic()-begin
            row,answer,requested = self.generate(kept,ids,limit,reuse,expected)
            if reuse:
                row['prefix_hit'] = row['reused'] >= len(prior)
            row.update(messages=len(kept), setup_s=overhead, step_s=time.monotonic()-begin)
            run['steps'][step] = row
            if i>=2:
                row['detour_s'] = time.monotonic()-detour
                row['first_from_detour_s'] = requested-detour+row['first_s']
            messages.append(slot.turn('assistant',answer))
            prior, active = ids, route
        run.update(total_s=time.monotonic()-start, detour_s=row['detour_s'],
                   guard=slot.telemetry(self.root,sample))
        require(not snapshots and not any(self.slots.iterdir()), 'unconsumed snapshots')
        print('Completed',case,arm,flush=True,file=sys.stderr)
        return run

    def run(self, smoke_only=False):
        info = self.slots.lstat()
        require(stat.S_ISDIR(info.st_mode) and not info.st_mode & 0o077 and
                info.st_uid==os.getuid() and not any(self.slots.iterdir()), 'expected private scratch')
        require(self.read('health')['status']=='ok','health')
        self.idle()
        slot.telemetry(self.root)
        for case in range(1 if smoke_only else len(CASES)):
            pairs = questions(case,self.fit_text)
            offset = max(0,case-1)
            for arm in ARMS[offset:]+ARMS[:offset]:
                self.sequence(case,arm,pairs)
            if case==0:
                require(all(valid(r) for r in self.report['runs']), 'smoke did not qualify')
                self.report['smoke_passed'] = True
        if not smoke_only:
            self.report.update(summary(self.report['runs']))
        self.idle()
        self.report.update(ok=True,phase='complete',guard=slot.telemetry(self.root))
        return self.report


def valid(run):
    return (not run['fallbacks'] and
            all(s['grade']=='pass' and s.get('prefix_hit', True) for s in run['steps'].values()))


def summary(runs):
    by_arm = {}
    out = dict(medians={},eligible=[])
    for arm in ARMS:
        rows = [r for r in runs if r['arm']==arm and r['case']]
        require([r['case'] for r in rows]==[1,2,3], 'incomplete trios')
        by_arm[arm] = rows
        times = dict(total_s=median(r['total_s'] for r in rows),
                     detour_s=median(r['detour_s'] for r in rows),
                     direct_s=median(r['steps']['direct']['step_s'] for r in rows))
        out['medians'][arm] = times
        if arm!='full':
            base = out['medians']['full']
            if (all(valid(r) for r in rows + by_arm['full']) and
                    all(a['detour_s']<b['detour_s'] for a,b in zip(rows,by_arm['full'])) and
                    times['total_s']<base['total_s'] and times['direct_s']<=base['direct_s']):
                out['eligible'].append(arm)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--smoke',action='store_true')
    args = parser.parse_args()
    lab = Trial(args.root)
    try:
        parent = Path(f'/proc/{os.getppid()}/cmdline').read_bytes().split(b'\0')
        require(parent[1:3]==[b'-B',os.fsencode(args.root/'worker.py')],'use guarded launcher')
        lab.run(args.smoke)
    except Exception as error:
        lab.report.update(ok=False,eligible=[],
                          error=str(error) if isinstance(error,slot.Rejected) else type(error).__name__)
        print(json.dumps(lab.report,allow_nan=False),flush=True)
        return 1
    print(json.dumps(lab.report,allow_nan=False),flush=True)
    return 0


if __name__=='__main__':
    sys.exit(main())
