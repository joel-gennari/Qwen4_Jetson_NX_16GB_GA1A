"""Exercise the actual bundled SSH peer on synthetic frames. No project access."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from .probe import source, stats, record
else:
    from probe import source, stats, record


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def request(proc, kind, data, *, overflow=False):
    proc.stdin.write(json.dumps([kind,data])+'\n')
    proc.stdin.flush()
    out = []
    for line in proc.stdout:
        event, value = json.loads(line)
        if event == 'done':
            return ''.join(out).strip()
        if event == 'fatal':
            raise ValueError('Session failed')
        if event == 'error':
            require(overflow and '/model ista32' in value, 'Unexpected rejection')
            out.append(value)
        elif event in ('result','text','selected'):
            out.append(value)
    raise ValueError('Lost connection')


def guard(previous):
    work, = set((Path.home()/'qwen4/runs').glob('tmp*/tmp*/monitor.csv')) - previous
    result = stats(work.parent)
    require(result['min_mib'] >= 1300 and result['max_c'] < 75, 'Missing memory margin')
    return result


def expanded(task):
    marker = '# helper.py'
    require(task.count(marker)==1, 'Unexpected frozen task')
    # Keep the contract and caller at the front and the broken code at the end.
    config = ''.join(f'item_{i:05d} = {100+i%900}\n' for i in range(800))
    return task.replace(marker, '# unrelated_settings.py\n'+config+'\n'+marker)


def exercise(proc, task, expected, path):
    previous = set((Path.home()/'qwen4/runs').glob('tmp*/tmp*/monitor.csv'))
    require(json.loads(proc.stdout.readline())[0]=='ready', 'Missing ready')
    require(request(proc,'model','ista').endswith('ista'), 'Fast selection')
    require('8,192 context' in request(proc,'status','short'), 'Fast status')
    answer = request(proc,'project',[task,'short'])
    require(sha256(answer.encode()).hexdigest()==expected, 'Fast repair changed')
    record(dict(fast_repair=True))
    long_task = expanded(task)
    error = request(proc,'project',[long_task,'short'],overflow=True)
    tokens = int(re.search(r'input uses ([0-9,]+) tokens',error)[1].replace(',',''))
    require(8192 < tokens <= 31744, 'Expected a long coding task')
    question = source(272,'BLUE')
    require(request(proc,'chat',[question,False,'short']).endswith('RED JADE BLUE'), 'Fast extraction')
    follow = 'Using the configuration from my previous message, repeat the start, middle and end codes. Reply with only the three words separated by spaces.'
    require('/model ista32' in request(proc,'chat',[follow,False,'short'],overflow=True), 'Expected overflow')
    record(dict(fast_recall=True, guard_rejected=True, **guard(previous)))
    require(request(proc,'model','ista32').endswith('ista32'), 'Long selection')
    require('32,768 context' in request(proc,'status','short'), 'Long status')
    require(request(proc,'chat',[follow,False,'short']).endswith('RED JADE BLUE'), 'History recall')
    record(dict(resize_recall=True, **guard(previous)))
    proposal = request(proc,'project',[long_task,'short'])
    with path.open('x') as out:
        out.write(proposal)
    record(dict(long_repair_tokens=tokens, sha256=sha256(proposal.encode()).hexdigest(), **guard(previous)))
    require(request(proc,'model','qwen4').endswith('qwen4'), 'Restore owner')


def main():
    root = Path(sys.argv[1])
    task, expected = json.loads((root/'case.json').read_text())
    with subprocess.Popen([sys.executable, '-EsBu', '-c', (root/'desktop.txt').read_text()],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
        try:
            exercise(proc, task, expected, root/'long.private')
        finally:
            proc.stdin.close()
            proc.wait()
        require(proc.returncode == 0, 'Peer exited unsuccessfully')
    record(dict(restored=True))


if __name__ == '__main__':
    main()
