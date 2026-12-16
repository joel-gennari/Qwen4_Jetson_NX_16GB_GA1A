"""Owner-only, loopback streaming trial. Print no prompts, completions or credentials."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import time

if __package__:
    from quality.stream92 import cases
    from chat.stream_sections import Cutoff, Gateway, revise
else:
    import cases
    from stream_sections import Cutoff, Gateway, revise


def run(info, name, arm):
    from ga1a_os.smoke import call

    client = Gateway(info['editor_port'], info['api_key'])
    old, new = cases.plan(name, False), cases.plan(name, True)
    start = time.monotonic()
    partial, ident = client.stream(old.prompt(), 201)
    cancel = time.monotonic()

    def ms(t):
        return round((time.monotonic() - t) * 1000, 1)

    if client.finished(ident)['status'] != 'interrupted':
        raise ValueError('Interruption was not recorded')
    while json.loads(call(8094, '/slots', 200))[0]['is_processing']:
        if ms(cancel) > 5000:
            raise TimeoutError('Slot stuck')
        time.sleep(0.02)
    row = dict(
        case=name,
        arm=arm,
        source_ms=round((cancel - start) * 1000, 1),
        release_ms=ms(cancel),
        lines=partial.count('\n'),
        source_hash=sha256(partial.encode()).hexdigest(),
        eligible=cases.valid(new, 1, ''.join(partial.splitlines(keepends=True)[: new.sections[0][1]])),
        calls=[],
        ok=False,
    )
    print(name, arm, 'cancelled', row['lines'], row['eligible'], flush=True)

    def generate(prompt):
        text, uid = client.stream(prompt)
        record = client.finished(uid)
        (step,) = record['steps']
        if record['status'] != 'stop' or step['phase'] != 'answer':
            raise RuntimeError('Unexpected response')
        row['calls'].append(
            {k: step.get(k) for k in ('elapsed_ms', 'prompt_tokens', 'cached_tokens', 'completion_tokens')}
        )
        return text

    try:
        result = revise(
            old,
            new,
            partial if arm == 'B' else '',
            generate,
            check_prefix=cases.valid,
            check_complete=lambda p, t: cases.valid(p, len(p.sections), t),
        )
        row.update(
            ok=True,
            kept=result.kept_lines,
            fallback=result.fallback,
            digest=sha256(result.text.encode()).hexdigest(),
        )
    except Cutoff as exc:
        record = client.finished(exc.ident)
        (step,) = record['steps']
        if record['status'] != 'cutoff':
            raise
        row['cutoff'] = True
        row['calls'].append(
            {k: step.get(k) for k in ('elapsed_ms', 'prompt_tokens', 'cached_tokens', 'completion_tokens')}
        )
    except ValueError:
        if not row['calls']:
            raise
    row['wall_ms'] = ms(cancel)
    return row


if __name__ == '__main__':
    sys.path.insert(0, str(Path.home() / '.local/share/ga1a-os/current'))
    from ga1a_os.headless import STATE, session

    info = session(STATE)
    if info['model_port'] != 8094 or not Path.cwd().name.startswith('stream92-'):
        sys.exit('Use a fresh trial directory on the reference Jetson')
    with open('rows.jsonl', 'x') as out:
        tasks = ['functions'] if sys.argv[1:] == ['--middle'] else list(cases.FORMATS)
        for i, arm in enumerate('BA' if tasks == ['functions'] else 'ABBAAB'):
            task = tasks[i // 2]
            row = run(info, task, arm)
            print(task, arm, row['ok'], row['wall_ms'], flush=True)
            print(json.dumps(row), file=out, flush=True)
