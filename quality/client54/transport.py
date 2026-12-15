"""Send a single synthetic request through a fresh detached guarded job."""
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

from quality.loop51.batch import ssh

REPO = Path(__file__).resolve().parents[2]


def idle_break():
    """Wait for normal idle release, then recheck the unchanged server before resume."""
    time.sleep(630)
    if int(ssh("awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo")) <= 1800:
        raise RuntimeError('headroom')
    slots = json.loads(ssh('flock -n runs/lock true && sha256sum --quiet -c boost.sha256 && '
                           'curl -fsS --max-time 80 http://127.0.0.1:8094/slots'))
    if len(slots)!=1 or slots[0]['is_processing'] is not False or slots[0]['n_ctx']!=32768:
        raise RuntimeError('Expected idle 32K boost')


class Live:
    def __init__(self, work):
        self.work = work
        self.rows = []
        self.guards = []

    def __call__(self, path, body):
        # Allow room for transient allocations above the one-second guard floor.
        for _ in range(10):
            available = int(ssh("awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo"))
            if available >= 1550:
                break
            time.sleep(3)
        else:
            raise RuntimeError('headroom')
        tmp = self.work/str(len(self.guards))
        tmp.mkdir(mode=0o700)
        for src, name in [('quality/review27/client.py','transport.py'), ('jetson/boost.sha256','boost.sha256'),
                          ('jetson/tune/monitor.py','monitor.py'), ('quality/decomp45/run','run'),
                          ('quality/client54/device.py','client.py')]:
            shutil.copyfile(REPO/src, tmp/name)
        if path=='native-check':
            shutil.copyfile(REPO/'chat/claude_protocol.py',tmp/'claude_protocol.py')
        if path=='ga1a':
            modules = ('editor request_usage cline_review idle_checks idle_review review_session review_transport '
                       'model_review clarification shared_work early specialists design_route boost_request')
            for name in ['chat/'+m+'.py' for m in modules.split()] + [
                    'quality/calculation51/solve.py','quality/calculation51/calculator.py']:
                (tmp/name).parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(REPO/name,tmp/name)
            shutil.copyfile(REPO/'quality/client54/integration.py',tmp/'integration.py')
        (tmp/'input.private').write_text(json.dumps([path,body]))
        files = sorted(f for f in tmp.rglob("*") if f.is_file())
        (tmp/'inputs.sha256').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  ' +str(f.relative_to(tmp))+'\n'
                                                for f in files))
        d = ssh('umask 077 && mktemp -d cli53-XXXXXXXXXX')
        if not re.fullmatch('cli53-[a-zA-Z0-9]{10}', d):
            raise RuntimeError('Invalid remote name')
        subprocess.run(['scp','-qr',*tmp.iterdir(),f'jetson:qwen4/{d}/'],check=True,timeout=30)
        (tmp/'remote').write_text(d)
        ssh(f'(nohup bash {d}/run >{d}/dispatch 2>&1 </dev/null & echo $! >{d}/pid)')
        deadline = time.monotonic()+245
        while time.monotonic()<deadline:
            code = ssh(f'cd {d} && if test -s exit; then cat exit; else echo waiting; fi')
            if code != 'waiting':
                break
            time.sleep(1)
        if code != '0':
            raise RuntimeError('guarded_batch_failed')
        files = ('dispatch','guard.csv','output.private','exit')
        subprocess.run(['scp','-q',*[f'jetson:qwen4/{d}/{f}' for f in files],tmp],check=True,timeout=30)
        if (tmp/'dispatch').read_text().count('"status":"ok"') != 2:
            raise RuntimeError('Unhealthy server')
        with (tmp/'guard.csv').open() as f:
            rows = list(csv.DictReader(f))
        self.guards.append(dict(peak_C=max(float(r['max_C']) for r in rows),
                                min_MiB=min(int(r['available_MiB']) for r in rows)))
        result = json.loads((tmp/'output.private').read_text())
        self.rows.append(dict(path=path, **{k:v for k,v in result.items() if k in ('status','seconds','usage','thought','budgets')}))
        return result
