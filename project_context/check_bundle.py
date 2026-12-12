"""Exercise source-fence routing through the live tunnel with a fixed synthetic file."""
from pathlib import Path
import json
import subprocess
import tempfile
import urllib.request
from scope import export_bundle,plan

def log_offset():
    return int(subprocess.check_output(['ssh','jetson','cd ~/qwen4 && stat -c %s "$(cat logs/latest)"']))

def check(root):
    file=Path("create-stock.py")
    src="def create(stock, held):\n    return stock - held\n"
    (root/file).write_text(src)
    result=plan(root,{file:len(src)},'create stock',4096,1)
    for i,(question,expected) in enumerate([('Refactor the function above.', 'edits'),('Explain the function.', 'coding')]):
        dest=root/f'{i}.txt'
        export_bundle(root,result,dest,question)
        start=log_offset()
        body=dict(model="qwen4",messages=[dict(role="user",content=dest.read_text())],max_tokens=2,temperature=0)
        req=urllib.request.Request("http://127.0.0.1:8094/v1/chat/completions", json.dumps(body).encode(), {"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=60) as response:
            assert json.load(response)['choices']
        command='cd ~/qwen4 && tail -c +%d "$(cat logs/latest)" | grep -oE "qwen4_route=[a-z]+"'%(start+1)
        labels=subprocess.check_output(['ssh','jetson',command],text=True).splitlines()
        print(expected,labels)
        if labels != ['qwen4_route='+expected]:
            raise RuntimeError("Interleaved traffic or unexpected route")

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp:
        check(Path(temp).resolve())
