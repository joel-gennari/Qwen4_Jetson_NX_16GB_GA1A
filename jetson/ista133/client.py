"""Run the actual workstation peer on the board using only synthetic frames."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

from workstation import guard, record, request, require, source


def exercise(proc, root):
    previous = set((Path.home()/'qwen4/runs').glob('tmp*/tmp*/monitor.csv'))
    require(json.loads(proc.stdout.readline())[0] == 'ready', 'Missing handshake')
    require(request(proc, 'model', 'ista32').endswith('ista32'), 'Selection failed')
    status = request(proc, 'status', 'short')
    require('32,768 context' in status and 'Exact prefix reuse' in status, 'Check profile')

    def check(label, op, frame, expected):
        start = monotonic()
        answer = request(proc, op, frame)
        elapsed = round(monotonic()-start, 3)
        require(answer.endswith(expected) if op == 'chat' else answer == expected, 'Recall failed')
        record(dict(probe=label, seconds=elapsed, match=True, **guard(previous)))

    question = source(156, 'BLUE')
    # Drop a one-turn instruction from the stored user message as the launcher does.
    check('chat', 'chat', [question+'\n\nReturn only the three codes.', False, 'short', question],
          'RED JADE BLUE')
    follow = 'Repeat the earlier start, middle and end codes. Only three words, separated by spaces.'
    check('follow', 'chat', [follow, False, 'short'], 'RED JADE BLUE')
    request(proc, 'new', None)
    check('reset', 'chat', [question, False, 'short'], 'RED JADE BLUE')
    check('project', 'project', [question, 'short'], 'RED JADE BLUE')
    check('edit', 'project', [source(156, 'GOLD'), 'short'], 'RED JADE GOLD')
    for label, prompt in json.loads((root/'projects.json').read_text()).items():
        if label.endswith('0'):
            request(proc, 'new', None)
        start = monotonic()
        answer = request(proc, 'project', [prompt, 'short'])
        elapsed = round(monotonic()-start, 3)
        with (root/(label+'.private')).open('x') as file:
            file.write(answer)
        record(dict(frame=label, seconds=elapsed, sha256=sha256(answer.encode()).hexdigest(),
                    **guard(previous)))
    require(request(proc, 'model', 'qwen4').endswith('qwen4'), 'Restore owner')


if __name__ == '__main__':
    peer = (Path(sys.argv[1])/'desktop.txt').read_text()
    with subprocess.Popen([sys.executable, '-EsBu', '-c', peer],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
        try:
            exercise(process, Path(sys.argv[1]))
        finally:
            process.stdin.close()
            process.wait()
        require(process.returncode == 0, 'Peer exited unsuccessfully')
    record(dict(restored=True))
