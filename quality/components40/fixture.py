"""Single disposable CLI file read against the guarded relay. No other tools."""
import json
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

import cline_session
import editor


def check(api, folder):
    base = f'http://127.0.0.1:{api.server_port}'+editor.BASE
    cmd,env = cline_session.configure(folder,base,api.key)
    root = folder/'demo'
    root.mkdir()
    marker = 'ORCHARD-17'
    (root/'fixture.txt').write_text(marker+'\n')
    generate = api.engine.generate
    sequence = []

    def safe(request, cancel=None):
        rows = list(generate(request,cancel))
        answer = ''.join(part for part,_ in rows)
        tag = 'read_file' if not sequence else 'attempt_completion'
        content = r'<path>fixture\.txt</path>' if not sequence else r'<result>[^<>]+</result>'
        pattern = r'\s*<'+tag+r'>\s*'+content+r'\s*(<task_progress>[^<>]*</task_progress>\s*)?</'+tag+r'>\s*'
        if len(sequence)>1 or not re.fullmatch(pattern,answer) or rows[-1][1]!='stop':
            raise RuntimeError('Unexpected tool or incomplete output')
        sequence.append(tag)
        yield from rows

    api.engine.generate = safe
    prompt = ('Read only fixture.txt using the read_file XML tool. Then return only the exact file contents '
              'using attempt_completion. No other tools. Do not run commands, write files or use the browser.')
    process = subprocess.run(cmd+['--act','--timeout','240','--json',prompt],cwd=root,env=env,
                             capture_output=True,text=True,stdin=subprocess.DEVNULL,timeout=285)
    events = [json.loads(line) for line in process.stdout.splitlines() if line.startswith('{')]
    return dict(exit=process.returncode, sequence=sequence,
                exact=any(e.get('say')=='completion_result' and e.get('text','').strip()==marker for e in events))


if __name__=='__main__':
    with editor.serve(secrets.token_urlsafe(32),model_port=18097) as http,tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(check(http,Path(tmp).resolve())))
