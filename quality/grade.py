"""Score a single function under a macOS sandbox and restricted Python environment."""
import json
from pathlib import Path
import re
import subprocess
import sys

PYTHON=Path(sys.executable).resolve()
POLICY=f'''(version 1)
(deny default)
(allow process-exec (literal "{PYTHON}") (literal "{PYTHON.parent.parent}/Resources/Python.app/Contents/MacOS/Python"))
(allow file-read-metadata)
(allow file-read* (subpath "/opt/homebrew/Cellar") (subpath "/opt/homebrew/opt")
    (subpath "/usr/lib") (subpath "/System") (literal "/dev/null")
    (literal "/dev/urandom") (literal "/dev/random") (literal "/"))
(allow sysctl-read)'''

def grade(name,text,cases,*,collections_check=False,islower_check=False):
    block=re.fullmatch(r'\s*```(?:python|py)?\s*\n(.*?)```\s*',text,re.S)
    src=(block.group(1) if block else text).strip()
    try:
        p=subprocess.run(['/usr/bin/sandbox-exec','-p',POLICY,str(PYTHON),'-ISB','-c',
                          Path(__file__).with_name('worker.py').read_text()],
                         input=json.dumps([name,src,cases,collections_check,islower_check]),text=True,capture_output=True,
                         env={'PATH':'/usr/bin:/bin','HOME':'/nonexistent','LANG':'en_US.UTF-8'},
                         close_fds=True,cwd='/',timeout=4)
    except subprocess.TimeoutExpired:
        return ['timeout']*len(cases)
    if p.returncode<0:
        return ['resource-limit']*len(cases)
    if p.returncode: raise RuntimeError('Isolated worker unavailable: '+p.stderr[:160])
    result=json.loads(p.stdout)
    if len(result)!=len(cases): raise ValueError('case count')
    return result
