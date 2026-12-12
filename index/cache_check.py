"""Time repeated vector search and a change in vocabulary using a temporary checkout."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
from unittest.mock import patch
import semantic
from retrieval import retrieve

with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,HOME=str(Path(d).resolve()),QWEN4_SEMANTIC='1'):
    repo=Path(d).resolve()/'demo'
    subprocess.run(['git','init','-q',str(repo)],check=True)
    for stem in ('Aircraft','Bridge','Dirt','Shuttle','Planet','Paper','House','Water'):
        (repo/(stem+'.py')).write_text('pass\n')
    subprocess.run(['git','-C',str(repo),'add','.'],check=True)
    query='How can we track airplanes?'
    retrieve(repo,'Aircraft',10000,4)
    real=semantic.subprocess.run
    calls=[]
    def count(args,*a,**kw):
        if args[0]=='/usr/bin/xcrun': calls.append(1)
        return real(args,*a,**kw)
    with patch.object(semantic.subprocess,'run',side_effect=count):
        for phase in ('initial','repeat','updated','reset'):
            if phase=='updated':
                (repo/'Aircraft.py').write_text('def taxiway(): pass\n')
            if phase=='reset': semantic.clear_cache()
            result=retrieve(repo,query,10000,4)
            print(json.dumps(dict(phase=phase,seconds=result['seconds'],backend=result['semantic'],
                                  refreshed=result['refreshed'],swift_runs=len(calls),
                                  hit=any(s['path']=='Aircraft.py' for s in result['selection']))))
