"""Replay the 28K inventory fixture using automatic search on a temporary Git repo."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import server
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'jetson/context'))
import probe

def run(home,live):
    os.environ['HOME']=str(home)
    repo=home/'inventory'
    repo.mkdir()
    subprocess.run(['git','init','-q',str(repo)],check=True)
    raw=probe.source(739)
    for name,body in re.findall(r'^# ([\w/]+\.py)\n(.*?)(?=^# |\Z)',raw,re.M|re.S):
        file=repo/name
        file.parent.mkdir(exist_ok=True)
        file.write_text(body)
    subprocess.run(['git','-C',str(repo),'add','.'],check=True)
    questions=[
        ('Give the values of AUDIT_TOPIC, RETRY_LIMIT, and ERROR_CODE in that order. Return only a JSON array.', ['amber-owl',6,'pale-lake']),
        ('What is DEFAULT_DEPOT, its entry in RESERVE, and the value of usable(100)? Return only a JSON array of these three values.', ['cedar',19,81]),
        ('What is the reserve for birch, then the reserve for elm? Return only a JSON array of the two numbers.', [73,28]),
    ]
    for q,expected in questions:
        chat=server.Chat(repo)
        rows=[]
        t=time.monotonic()
        chat.action(dict(op='send' if live else 'preview',question=q,mode='focus'),rows.append)
        seconds=time.monotonic()-t
        ctx=rows[0]['context']
        out=dict(question=q,expected=expected,selected=[f['path'] for f in ctx['files']],indexed=ctx['indexed'],
                 bytes=ctx['bytes'],lookup_s=ctx['seconds'],total_s=round(seconds,3))
        if live:
            answer=chat.transcript[0][1]
            try: correct=json.loads(answer)==expected
            except ValueError: correct=False
            out.update(rows[-1],answer=answer,correct=correct)
        print(json.dumps(out),flush=True)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        run(Path(d).resolve(),sys.argv[1:]==['--live'])
