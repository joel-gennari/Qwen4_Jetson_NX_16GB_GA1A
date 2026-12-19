"""Private, detached context screen on the reference resident installation."""
import json
import re
from hashlib import sha256
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def flags(cache, k):
    if k not in (32, 40, 48, 56, 64) or cache not in ('f16', 'q8_0') or (cache == 'f16' and k != 32):
        raise ValueError('Unsupported screen')
    return ('-ctk', cache, '-ctv', cache, '-lv', '4')


def screen(r, trial, cache, k, batch=512):
    import probe
    options = flags(cache, k)
    trial.require(batch in (256, 512) and (batch == 512 or cache == "q8_0"), "Batch")
    jobs = json.loads((HERE/'traded.json').read_text())
    s = r.s
    with r.lock(r.h.STATE/r.SWITCH):
        r.stop_idle()
        try:
            with r.lock(s.ROOT/'runs/lock'), tempfile.TemporaryDirectory(dir=s.ROOT/'runs') as folder:
                r.environment_clear()
                _, opts, _, libs = r.settings(Path(folder))
                log = HERE/'server.log'
                with log.open('xb') as stream, s.running_ista(
                        HERE, r.terminal, k*1024, (*opts, *options), log=stream,
                        batch=batch, libraries=libs) as model:
                    sizes = re.findall(r' n_(?:u)?batch += (\d+)', log.read_text())
                    trial.require(set(sizes) == {str(batch)}, 'Batch mismatch')
                    trial.record(dict(cache=cache, k=k, batch=batch, **probe.stats(HERE)))
                    with (HERE/'records.jsonl').open('x') as records:
                        for job in jobs:
                            name = job['name']
                            row = trial.ask(model,[trial.user(job['prompt'])],HERE/(name+'.private'),penalty=0.0)
                            print(json.dumps(dict(name=name, **row)), file=records, flush=True)
                            trial.record(dict(name=name, **row))
                    n = probe.fit(model)
                    for kind,code in [('fresh','BLUE'),('edit','GOLD'),('repeat','GOLD')]:
                        row = trial.ask(model,[trial.user(probe.source(n,code))],reuse=kind!='fresh')
                        match = row['finish']=='stop' and row['sha256']==sha256(('RED JADE '+code).encode()).hexdigest()
                        trial.record(dict(kind=kind,match=match,**row))
                        trial.require(match and 1032 <= model.context-row['tokens'] <= 1072,'Recall')
                        trial.require(kind=='fresh' or row['cached']>=row['tokens']-512,'Prefix reuse')
                info = dict(**probe.stats(HERE),**probe.dispatch(log))
                trial.record(info)
                trial.require(info['min_mib']>=1300 and info['max_c']<75 and info['coding']==10
                              and info['four_rows'] and info['graph_hits']>0,'Qualification')
        finally:
            r.start()
            (HERE/"key").unlink(missing_ok=True)
            trial.record(dict(restored=True))


if __name__ == '__main__':
    sys.path.insert(0,str(Path.home()/'.local/share/ga1a-os/current'))
    import ga1a_os
    ga1a_os.__path__.insert(0,str(Path.home()/'.local/share/ga1a-ista/current/ga1a_os'))
    from ga1a_os import ista_resident
    sys.path.append(str(HERE))
    import trial
    screen(ista_resident,trial,sys.argv[1],int(sys.argv[2]), *map(int,sys.argv[3:]))
