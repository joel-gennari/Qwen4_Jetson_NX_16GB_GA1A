"""Confirm the selected 32K profile on the live slot without saving answers."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))
from bench import generate
import transport


def check():
    here = Path(__file__).resolve().parent
    groups = json.loads((here/'tasks.json').read_text())
    chosen = {'check_calendar','rename_key','quota','json_rotate'}
    cases = {j['task'][0]:j for group in groups for j in group if j['task'][0] in chosen}
    if cases.keys()!=chosen:
        raise ValueError('Unexpected reference set')
    pid = Path('logs/server.pid').read_text().strip()
    log = Path(Path('logs/latest').read_text().strip())
    for name,job in cases.items():
        transport.idle()
        offset = log.stat().st_size
        result = generate(8094,job['task'],0)
        digest = hashlib.sha256(result.pop('answer').encode()).hexdigest()
        with log.open('rb') as f:
            f.seek(offset)
            routes = [l.split(b'qwen4_route=')[1].split()[0].decode() for l in f if b'qwen4_route=' in l]
        ref = job['expected']
        if (routes!=[ref['route']] or result['finish']!='stop' or result['timings']['cache_n']
                or digest!=ref['sha256'] or result['timings']['predicted_n']!=ref['predicted_n']
                or Path('logs/server.pid').read_text().strip()!=pid):
            raise ValueError('Unexpected live result on '+name)
        print(json.dumps(dict(case=name,route=routes[0],sha256=digest,verified=True,
                              tokens=result['timings']['predicted_n'],wall_s=result['total_s'])),flush=True)
    transport.idle()


if __name__ == '__main__':
    check()
