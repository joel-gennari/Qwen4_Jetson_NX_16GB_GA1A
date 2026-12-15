"""Private synthetic edit trial. The model never sees grading keys or executes files."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

BUNDLE = Path(__file__).resolve().parent


def put(root, name, text):
    path = root/name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def make_plan(root):
    put(root, 'caller.txt', 'Routing uses the key region. Maximum capacity is 24.\n')
    put(root, 'config.json', '{"area":"north","capacity":18,"tag":"004"}\n')
    put(root, 'export.json', '{"region":"old","remaining":0}\n')
    put(root, 'display.py', 'def render(tag):\n    return str(int(tag))\n')
    config = dict(id='settings', path='config.json', json=dict(region='north', capacity=24, tag='004'))
    export = dict(id='exported', path='export.json', json=dict(region='north', remaining=17))
    display = dict(id='text', path='display.py', exact='def render(tag):\n    return str(tag)\n')
    original = dict(id='caller', path='caller.txt', exact='Routing uses the key region. Maximum capacity is 24.\n')
    return dict(goal='Migrate the parcel board to the new routing settings and retain printed tag widths.',
                rules=['Keep the given field spelling and types. Preserve any leading zeros on a tag.'],
                baseline=[original], integration=[config, export, display, original],
                max_tokens=1024, thinking=256, max_retries=1, max_attempts=6,
                steps=[
                    dict(id='settings', target='config.json', needs=[], reads=['caller.txt'], checks=[config],
                         work='In the JSON object rename area to the routing key in the caller and set capacity to its maximum. Preserve the other values. Return only valid JSON.'),
                    dict(id='export', target='export.json', needs=['settings'], reads=['config.json'], checks=[export],
                         work='Update both fields of the existing JSON object. Copy region from the new settings and set remaining to capacity less the seven places already used. No other fields.'),
                    dict(id='display', target='display.py', needs=['export'], reads=['config.json'],
                         checks=[dict(id='syntax', path='display.py', python_syntax=True), display],
                         work='Remove the nested integer conversion, keeping the outer str call. Preserve the function header and indentation exactly. Output just the complete Python file.') ])


def command(state, *args, data=None, bundle=BUNDLE, timeout=480):
    proc = subprocess.run([sys.executable, '-B', '-m', 'ga1a_worker', '--state', str(state), *args],
                          cwd=bundle, input=json.dumps(data) if data else '', text=True,
                          capture_output=True, timeout=timeout)
    if proc.returncode:
        raise RuntimeError('Unexpected CLI exit in '+args[0])
    return proc.stdout


def run(bundle=BUNDLE, port=8094):
    start = time.monotonic()
    with TemporaryDirectory() as tmp:
        temp = Path(tmp).resolve()
        root = temp/'project'
        state = temp/'state'
        plan = make_plan(root)

        def cli(*args, data=None):
            return command(state, *args, data=data, bundle=bundle)

        job = json.loads(cli('submit', '--workspace', str(root), '--allow-read', '--allow-edits', data=plan))['id']
        cli('serve', '--port', str(port), '--once')
        initial = json.loads(cli('status', job))
        cli('serve', '--port', str(port), '--drain')
        status = json.loads(cli('status', job))
        # Independent file inspection, without executing the generated Python.
        matches = []
        for rule in plan['integration']:
            text = (root/rule['path']).read_text()
            if 'json' in rule:
                try:
                    matches.append(json.loads(text) == rule['json'])
                except ValueError:
                    matches.append(False)
            else:
                matches.append(text == rule['exact'])
        usage = status['usage']
        timed = [u for u in usage if 'tokens' in u and 'generation_ms' in u]
        generated = sum(u['tokens'] for u in timed)
        ms = sum(u['generation_ms'] for u in timed)
        result = dict(complete=status['status'] == 'complete', after_first=len(initial['done']),
                      steps=len(status['done']), attempts=status['attempts'], verified=matches,
                      timed_calls=len(timed), tokens=generated, generation_ms=round(ms, 3),
                      generation_tps=round(1000*generated/ms, 2) if ms else None,
                      wall_s=round(time.monotonic()-start, 3))
        if result['complete'] and (not all(matches) or len(status['done']) != 3):
            raise AssertionError('False success')
        return result


if __name__ == '__main__':
    print(json.dumps(run()))
