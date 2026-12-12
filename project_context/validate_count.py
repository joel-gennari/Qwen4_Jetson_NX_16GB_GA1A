"""Send only fixed synthetic samples to the Jetson tokenizer. Never read user files."""
import json
from pathlib import Path
import subprocess
import sys
import urllib.request

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'jetson/context'))
from probe import source

samples={
    'inventory':source(739),
    'python':"def total(stock, held):\n    return max(0, stock - held - 471)\n"*150,
    'typescript':"export type Stock = { id: string; count: number };\r\nconst x = items.map(({id}) => id);\r\n"*120,
    'cpp':"#include <cstdint>\nvoid tick(Entity& e, float dt) {\n\te.angle += dt * 1.5f;\n}\n"*115,
    'unicode':"café 小球 ⚪️ orbit 👾 Δt Straße e\u0301\n"*80,
    'prose':"We'll check which user's item hasn't arrived. 12345.\n\n"*170,
}

if __name__=='__main__':
    js="""import {count} from './count.mjs'; import {readFileSync} from 'node:fs';
    console.log(JSON.stringify(JSON.parse(readFileSync(0,'utf8')).map(count)))"""
    local=json.loads(subprocess.check_output(['node','--input-type=module','-e',js],cwd=here,
                        input=json.dumps(list(samples.values())).encode()))
    # Only the synthetic text literals above are sent to the fixed endpoint.
    failed=False
    for (name,text),n in zip(samples.items(),local):
        payload=json.dumps(dict(content=text,add_special=False)).encode()
        req=urllib.request.Request('http://127.0.0.1:8094/tokenize',payload,{'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=30) as response:
            m=len(json.load(response)['tokens'])
        print(name,n,m)
        failed |= n!=m
    sys.exit(failed)
