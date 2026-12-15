"""Paired whole-file edits on synthetic data. No generated text is executed or exported."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

if __package__:
    from .project import command, put
else:
    from project import command, put


def fixtures():
    fields = 'name town postal_code phone email street country office carrier account region destination'.split()
    text = '\n\n\n'.join(
        f'def get_{field}(row):\n    """Read the {field} field."""\n    return row.get("{field}", "")'
        for field in fields) + '\n'
    yield ('address.py', text, text.replace('row.get("postal_code", "")', 'row.get("postal_code", "unknown")'),
           'Change only the default value used in get_postal_code to the string "unknown". Preserve every other character, including empty lines.')
    data = [{'zone': i, 'capacity': 9+i, 'active': True} for i in range(1, 17)]
    table = json.dumps(data, indent=2)+'\n'
    for row in data:
        if row['zone'] in (2, 8, 13):
            row['active'] = False
    yield ('zones.json', table, json.dumps(data, indent=2)+'\n',
           'Set active to false for zones 2, 8 and 13. Change nothing else, including the two-space indentation, key order and line breaks.')
    table = '# Stations\n\n| ID | Name | Area |\n| --- | --- | --- |\n'
    table += ''.join(f'| {i:03} | {field.title()} | North |\n' for i, field in enumerate(
        'river park mall jetty wharf lane west museum depot mill brick oak cliff forest falls ravine court gate quarry ridge pond pool harbour crossing'.split(), 1))
    yield ('stations.md', table, table.replace('| Mill | North |', '| Mill | South |'),
           'Move Mill to the South area. Preserve every other character, including spaces and leading zeroes. Keep the title and entire table.')


def run(path, old, new, work, thinking, port):
    with TemporaryDirectory() as tmp:
        state = Path(tmp).resolve()/'state'
        root = state.parent/'project'
        put(root, path, old)
        checks = [dict(id='bytes', path=path, sha256=hashlib.sha256(new.encode()).hexdigest())]
        plan = dict(goal='Update the station data with the requested correction.',
                    rules=['Preserve file formatting and all unrelated data.'],
                    max_tokens=2048, thinking=thinking, max_retries=0, max_attempts=1,
                    steps=[dict(id='revise', work=work, target=path, needs=[], reads=[], checks=checks)],
                    integration=checks)
        started = time.monotonic()
        job = json.loads(command(state, 'submit', '--workspace', str(root), '--allow-read',
                                 '--allow-edits', data=plan))['id']
        command(state, 'serve', '--drain', '--port', str(port))
        status = json.loads(command(state, 'status', job))
        elapsed = time.monotonic()-started
        target = (root/path).read_bytes()
        passed = target == new.encode()
        if (status['status'] == 'complete') != passed or target not in (old.encode(), new.encode()):
            raise AssertionError('False completion or unsafe rollback')
        usage = status['usage']
        row = dict(kind=path.split('.')[-1], thinking=thinking, complete=passed,
                   attempts=status['attempts'], wall_s=round(elapsed, 4))
        if len(usage) == 1:
            row.update({k: usage[0].get(k) for k in ('tokens', 'generation_ms', 'input_tokens')})
        return row


if __name__ == '__main__':
    for i, fixture in enumerate(fixtures()):
        for budget in ((256, 0) if i % 2 == 0 else (0, 256)):
            print(json.dumps(run(*fixture, budget, 8094)), flush=True)
