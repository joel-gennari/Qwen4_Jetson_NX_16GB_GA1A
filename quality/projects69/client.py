"""Application checks on disposable JSON projects. Emit only measurements."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

if __package__:
    from quality.worker68live.project import command, put
else:
    from project import command, put


# Each row specifies a file, the old object, its reference, its reads and the user task.
HARBOUR = [
    ('ports', dict(east='A', west='B'), dict(east='07', west='12'), ['brief'],
     'Replace port codes from the brief. Preserve leading zeros.'),
    ('zones', {'A': 'bay', 'B': 'bay'}, {'07': 'bay', '12': 'outer'}, ['ports'],
     'Replace all old keys with current port codes. East is bay and west is outer.'),
    ('fares', dict(bay=100, outer=180), dict(bay=240, outer=360), ['zones', 'brief'],
     'For each zone in zones.json set the fare in cents from the brief.'),
    ('passes', dict(bay=60, outer=90), dict(bay=120, outer=180), ['fares'],
     'Set each pass price to half the corresponding fare, in whole cents.'),
    ('fees', dict(bay=0, outer=0), dict(bay=24, outer=36), ['fares'],
     'Set each zone fee to one tenth of that zone’s full fare, in whole cents.'),
    ('invoice', dict(east=10, west=20), dict(east=144, west=216), ['ports', 'zones', 'passes', 'fees'],
     'For each direction look up the zone by port code. Set invoice to pass price plus fee for that zone.'),
]
STUDIO = [
    ('channels', dict(voice='V', music='M'), dict(voice='talk', music='band'), ['brief'],
     'Replace the two channel codes from the brief.'),
    ('buses', {'V': 'mono', 'M': 'mono'}, dict(talk='mono', band='stereo'), ['channels'],
     'Replace old keys by current channel codes. Route voice to mono and music to stereo.'),
    ('rates', dict(mono=20, stereo=30), dict(mono=48, stereo=96), ['buses', 'brief'],
     'Use the brief to set the numeric rate of each bus in buses.json.'),
    ('buffers', dict(mono=2, stereo=4), dict(mono=6, stereo=12), ['rates'],
     'Set each buffer size to its bus rate divided by eight, as an integer.'),
    ('reserves', dict(mono=1, stereo=1), dict(mono=3, stereo=6), ['buffers'],
     'Set each bus reserve to half its buffer size, as an integer.'),
    ('limits', dict(voice=5, music=7), dict(voice=9, music=18), ['channels', 'buses', 'buffers', 'reserves'],
     'For each input use its channel code to find the bus. Set its limit to that bus’s buffer size plus reserve.'),
]


def fare(cfg, direction, ticket, fee):
    zone = cfg['zones'][cfg['ports'][direction]]
    if ticket == 'invoice':
        return cfg['invoice'][direction]
    cents = cfg[ticket][zone]
    return cents + cfg['fees'][zone] if fee else cents


def mix(cfg, source, blocks):
    bus = cfg['buses'][cfg['channels'][source]]
    if blocks > cfg['limits'][source]:
        return 'full'
    pool = 'main' if blocks <= cfg['buffers'][bus] else 'reserve'
    free = cfg['buffers'][bus] + cfg['reserves'][bus] - blocks
    return bus, cfg['rates'][bus], pool, free


PROJECTS = {
    'harbour': ('Update the commuter ferry price tables.',
                'East port code 07, west port code 12. Bay fare 240 cents, outer fare 360 cents.\n',
                HARBOUR, fare, [
                    (('east', 'fares', False), 240), (('west', 'fares', False), 360),
                    (('east', 'passes', False), 120), (('west', 'passes', False), 180),
                    (('east', 'fares', True), 264), (('west', 'fares', True), 396),
                    (('east', 'passes', True), 144), (('west', 'passes', True), 216),
                    (('east', 'invoice', False), 144), (('west', 'invoice', False), 216)]),
    'studio': ('Reconfigure the recording desk for two inputs.',
               'Voice channel code talk, music channel code band. Mono rate 48, stereo rate 96.\n',
               STUDIO, mix, [
                   (('voice', 0), ('mono', 48, 'main', 9)), (('music', 0), ('stereo', 96, 'main', 18)),
                   (('voice', 6), ('mono', 48, 'main', 3)), (('music', 12), ('stereo', 96, 'main', 6)),
                   (('voice', 7), ('mono', 48, 'reserve', 2)), (('music', 13), ('stereo', 96, 'reserve', 5)),
                   (('voice', 9), ('mono', 48, 'reserve', 0)), (('music', 18), ('stereo', 96, 'reserve', 0)),
                   (('voice', 10), 'full'), (('music', 19), 'full')]),
}


def path(name):
    return name + ('.txt' if name == 'brief' else '.json')


def create(root, name):
    goal, brief, rows, _, _ = PROJECTS[name]
    put(root, path('brief'), brief)
    baseline = [dict(id='brief', path=path('brief'), exact=brief)]
    steps = []
    integration = baseline.copy()
    for i, (key, old, reference, reads, task) in enumerate(rows):
        target = path(key)
        put(root, target, json.dumps(old)+'\n')
        checks = ([dict(id=key, path=target, json=reference)] if i < 4 else
                  [dict(id=f'{key}{j}', path=target, contains=json.dumps(field))
                   for j, field in enumerate(old)])
        integration.extend(checks)
        steps.append(dict(id=key, target=target, work=task, reads=list(map(path, reads)),
                          needs=[r for r in reads if r != 'brief'], checks=checks))
    return dict(goal=goal, rules=['Return one JSON object. Keep the existing keys unless the step replaces them.',
                                  'All numbers must be integers. Use strings for codes.'],
                steps=steps, baseline=baseline, integration=integration,
                max_tokens=1024, thinking=256, max_attempts=12, max_retries=1)


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('Duplicate JSON field')
    return obj


def score(root, name):
    _, brief, rows, consumer, cases = PROJECTS[name]
    cfg, wrong = {}, []
    for key, _, expected, *_ in rows:
        try:
            obj = json.loads((root/path(key)).read_text(), object_pairs_hook=unique)
            # Only flat, bounded JSON data ever reaches the consumer.
            if (type(obj) is dict and len(obj) == 2
                    and all(type(x) in (str, int) for x in obj.values())):
                cfg[key] = obj
        except (ValueError, RecursionError):
            pass
        if cfg.get(key) != expected:
            wrong.append(key)
    passed = 0
    for args, expected in cases:
        try:
            passed += consumer(cfg, *args) == expected
        except (KeyError, TypeError):
            pass
    preserved = (root/path('brief')).read_bytes() == brief.encode()
    return dict(brief_preserved=preserved, wrong_files=wrong, passed=passed, cases=len(cases),
                independent_pass=preserved and not wrong and passed == len(cases))


def run(name, bundle=Path(__file__).resolve().parent, port=8094):
    with TemporaryDirectory() as tmp:
        state = Path(tmp).resolve()/'state'
        root = state.parent/'project'
        plan = create(root, name)

        def cli(*args, data=None):
            return command(state, *args, data=data, bundle=bundle)

        started = time.monotonic()
        job = json.loads(cli('submit', '--workspace', str(root), '--allow-read', '--allow-edits',
                             data=plan))['id']
        cli('serve', '--port', str(port), '--once')
        before = json.loads(cli('status', job))
        cli('serve', '--port', str(port), '--drain')
        status = json.loads(cli('status', job))
        checks = score(root, name)
        elapsed = time.monotonic() - started
        # Count reserved attempts, including invalid replies with no usage record.
        ledger = json.loads((state/(job+'.job')).read_bytes())['job']['ledger']['attempts']
        if len(ledger) != status['attempts']:
            raise RuntimeError('Inconsistent attempt accounting')
        counts = Counter(row['step'] for row in ledger)
        done = status['done']
        first = [key for key in done if counts[key] == 1]
        recovered = [key for key in done if counts[key] > 1]
        timed = [u for u in status['usage'] if 'generation_ms' in u and 'tokens' in u]
        ms = sum(u['generation_ms'] for u in timed)
        tokens = sum(u['tokens'] for u in timed)
        complete = status['status'] == 'complete'
        restarted = before['attempts'] == 1 and before['attempts'] < len(ledger)
        return dict(project=name, status=status['status'], reason=status['reason'],
                    after_first=len(before['done']), restarted=restarted,
                    done=len(done), attempts=len(ledger), retries=len(ledger)-len(counts),
                    first_accepted=len(first), recovered=len(recovered), attempts_by_step=dict(counts),
                    false_pass=complete and not checks['independent_pass'],
                    verified=complete and restarted and len(done) == len(plan['steps'])
                    and checks['independent_pass'], **checks,
                    timed_calls=len(timed), untimed_attempts=len(ledger)-len(timed),
                    tokens=tokens, generation_ms=round(ms, 4),
                    generation_tps=round(1000*tokens/ms, 2) if ms else None,
                    wall_s=round(elapsed, 4))


if __name__ == '__main__':
    for project_name in PROJECTS:
        print(json.dumps(run(project_name)), flush=True)
