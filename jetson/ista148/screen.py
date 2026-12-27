"""Full five-layer trials. The resident owner is restored independently of SSH."""
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def settings(profile,opts,previous):
    if profile not in ('128','192','256','288'):
        raise ValueError('Unsupported profile')
    return int(profile), previous.flags(opts,128,True)


def jobs_by_name(blocks):
    return {job['name']: job for block in blocks for job in block}


def run(r,trial,probe,study,previous):
    blocks = json.loads((HERE/'jobs.json').read_text())
    profile = (HERE/'profile').read_text()
    s = r.s
    r.h.check_board()
    s.verify_files(r.engine)
    with r.lock(r.h.STATE/r.SWITCH):
        r.stop_idle()
        try:
            with r.lock(s.ROOT/'runs/lock'), tempfile.TemporaryDirectory(dir=s.ROOT/'runs') as folder:
                r.environment_clear()
                _,opts,base_batch,libs = r.settings(Path(folder),'ista64')
                trial.require(base_batch==256 and len(blocks)==3,'Profile')
                batch,flags = settings(profile,opts,previous)
                if batch in (128,192):
                    import timing
                    timing.arm(r,trial,probe,study,previous,sys.modules[__name__],jobs_by_name(blocks),
                               0,batch,opts,libs)
                for i,jobs in enumerate(blocks):
                    r.environment_clear()
                    work = HERE/f'{i}-128'
                    work.mkdir()
                    log = work/'server.log'
                    label = dict(block=i,k=128,batch=batch,profile=profile)
                    try:
                        with log.open('xb') as stream, s.running_ista(
                                work,r.terminal,131072,flags,log=stream,batch=batch,libraries=libs) as model:
                            trial.record(dict(**label,**probe.stats(work)))
                            for job in jobs:
                                name = job['name']
                                request = dict(job,limit=1024 if job['budget']==512 else 5120,penalty=0.0)
                                row = study.ask(model,request,work/(name+'.private'))
                                trial.record(dict(**label,name=name,**row))
                            if i==2:
                                previous.recall(model,trial,probe,label,s)
                    finally:
                        (work/'key').unlink(missing_ok=True)
                    info = dict(**probe.stats(work),**probe.dispatch(log))
                    trial.record(dict(**label,**info))
                    trial.require(info['min_mib']>=1300 and info['max_c']<75 and
                                  info['routes']==info['coding']==len(jobs)+1+3*(i==2) and
                                  info['four_rows'] and info['graph_hits']>0,'Guard or dispatch')
        finally:
            r.start()
            r.attach()
            trial.record(dict(restored=True))


if __name__ == '__main__':
    sys.path.insert(0,str(Path.home()/'.local/share/ga1a-os/current'))
    import ga1a_os
    ga1a_os.__path__.insert(0,str(Path.home()/'.local/share/ga1a-ista/current/ga1a_os'))
    from ga1a_os import ista_resident
    sys.path.append(str(HERE))
    import trial, probe, study, previous
    run(ista_resident,trial,probe,study,previous)
