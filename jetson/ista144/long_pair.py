"""Live capacity diagnostic for the updated resident. Synthetic peer frames only."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from unittest.mock import patch

from ga1a_os import desktop, ista_harness
from jetson.ista136.bundle import fixture, render
from jetson.ista143.report import require
from jetson.ista144.review import pair
from quality.ista136.fixture import build
from quality.ista136.projects import Case, Module, digest


def lane_counts(rows):
    return [len({person for lane,person in rows if lane==key}) for key in sorted({a for a,b in rows})]


def spare_seats(counts, limit):
    return sum((-n)%limit for n in counts)


def record():
    case = Case('shuttles','Shuttle attendance',('lane','person'),'limit',
                Module(lane_counts,'rows','Each row contains a lane ID and a person ID. A person can ride in several lanes. Count each person only once per lane. Return the counts in ascending lane ID order.', '[person for lane, person in rows]'),
                Module(spare_seats,'counts, limit','Each lane uses the minimum number of shuttles needed to take everyone in that lane. A shuttle has limit seats, with limit positive. Lanes never share shuttles. Return the total number of unused seats across all lanes.', 'sum(counts) % limit'),
                ([[2,4],[1,7],[2,4],[2,7],[2,5]],3),
                ([2,1],[1,1],[2,2],[3,1],[2,3]), (1,2,3,6), (1,2,3,5))
    return case,build(case,invalid_row='min(row) < 0'),case.checks()


def prompt():
    _,job,_ = record()
    # Artificial prior turns for a capacity probe only. Project sharing caps stay unchanged.
    history = [(f'Archived schedule for route {n:05d}, region {n%35:02d}.',
                f'Previous departure number {n%257:03d} was recorded.') for n in range(1400)]
    with fixture(job) as ws:
        parts,_ = render(ws,job,'trace')
        return ista_harness.pair_prompt(parts,job['prompt'],history)


def frozen():
    return dict(prompt=digest(prompt()),checks=digest(record()[2]))


def run(folder):
    folder.mkdir(mode=0o700)
    text = prompt()
    with desktop.connection() as link:
        require(link.resident and link.default_profile=='ista64','Expected updated owner')
        def select(profile):
            require(link.request('model',profile)==profile and link.paired and link.prefix,'Profile')
            out = StringIO()
            with redirect_stdout(out):
                link.request('status','deep')
            require(('65,536' if profile=='ista64' else '32,768')+' context' in out.getvalue(),'Context')
        def recall(question):
            with redirect_stdout(StringIO()):
                return link.request('chat',[question,False,'short'])
        try:
            select('ista64')
            require(recall('Remember the code PLUM. Reply with only the code.')=='PLUM','Initial chat')
            select('ista32')
            require(recall('What was the code? Reply with only the code.')=='PLUM','Resized history')
            try:
                link.request('pair',[text,'deep'])
            except ValueError as exc:
                match = re.search(r'input uses ([0-9,]+) tokens. Limit 27,648',str(exc))
                require(match,'32K admission')
                size = int(match[1].replace(',',''))
                require(32768<size<=60416,'Expected a long prompt')
                print('32K rejected',size,flush=True)
            else:
                raise ValueError('Expected rejection')
            select('ista64')
            require(recall('Repeat the saved code only.')=='PLUM','Restored history')
            start = time.monotonic()
            answer = link.request('pair',[text,'deep'])
            result = dict(tokens=size, seconds=round(time.monotonic()-start,3),
                          sha256=sha256(answer.encode()).hexdigest())
            (folder/'answer.private').write_text(answer)
            (folder/'receipt.json').write_text(json.dumps(result))
            print(result)
        finally:
            require(link.request('detach')=='ista64','Restore')


def grade(folder, approved):
    text = (folder/'answer.private').read_text()
    row = json.loads((folder/'receipt.json').read_text())
    require(approved==row['sha256']==sha256(text.encode()).hexdigest(),'Review changed')
    print(json.dumps(dict(**row,**pair('shuttles',text,'stop',record())),indent=2))


if __name__=='__main__':
    require(frozen()==json.loads(Path(__file__).with_name('long.json').read_text()),'Changed long probe')
    folder = Path(sys.argv[2])
    if sys.argv[1]=='live':
        run(folder)
    elif sys.argv[1]=='grade-reviewed':
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ,HOME=home,USERPROFILE=home):
            grade(folder,sys.argv[3])
    else:
        raise SystemExit('Use live or grade-reviewed')
