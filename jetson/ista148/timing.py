"""Alternating timing screen. Only previously reviewed synthetic prompts."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ORDER = ((256,288),(288,256),(256,288))
TASKS = ('page_chunks','fill_samples','highlight')


def arm(r,trial,probe,study,previous,screen,jobs,i,batch,opts,libs):
    s = r.s
    r.environment_clear()
    _,flags = screen.settings(str(batch),opts,previous)
    profile = (HERE/'profile').read_text()
    one = profile=='timing-one'
    lookup = profile!='coding'
    if one:
        idx = flags.index('--ctx-checkpoints')+1
        flags = (*flags[:idx],'1',*flags[idx+1:])
    work = HERE/('pilot-128' if batch==128 else f'{i}-{batch}')
    work.mkdir()
    log = work/'server.log'
    label = dict(block=i,batch=batch,checkpoints=1 if one else 2)
    try:
        with log.open('xb') as stream, s.running_ista(
                work,r.terminal,131072,flags,log=stream,batch=batch,libraries=libs) as model:
            for name in TASKS:
                request = dict(jobs[name],limit=1024,penalty=0.0)
                row = study.ask(model,request,work/(name+'.private'))
                trial.record(dict(**label,name=name,**row))
            if lookup:
                row = trial.ask(model,[trial.user(probe.source(735,'BLUE'))])
                trial.record(dict(**label,name='recall',**row))
                trial.require(row['finish']=='stop' and
                              row['sha256']==sha256(b'RED JADE BLUE').hexdigest(),'Recall')
    finally:
        (work/'key').unlink(missing_ok=True)
    info = dict(**probe.stats(work),**probe.dispatch(log))
    trial.record(dict(**label,**info))
    trial.require(info['min_mib']>=1300 and info['max_c']<75 and
                  info['routes']==info['coding']==len(TASKS)+1+lookup and
                  info['four_rows'] and info['graph_hits']>0,'Guard or dispatch')


def run(r,trial,probe,study,previous,screen):
    jobs = {j['name']:j for block in json.loads((HERE/'jobs.json').read_text()) for j in block}
    s = r.s
    r.h.check_board()
    s.verify_files(r.engine)
    with r.lock(r.h.STATE/r.SWITCH):
        r.stop_idle()
        try:
            with r.lock(s.ROOT/'runs/lock'), tempfile.TemporaryDirectory(dir=s.ROOT/'runs') as folder:
                r.environment_clear()
                _,opts,base_batch,libs = r.settings(Path(folder),'ista64')
                trial.require(base_batch==256,'Control')
                for i,order in enumerate(ORDER):
                    for batch in order:
                        arm(r,trial,probe,study,previous,screen,jobs,i,batch,opts,libs)
        finally:
            r.start()
            r.attach()
            trial.record(dict(restored=True))


if __name__=='__main__':
    sys.path.insert(0,str(Path.home()/'.local/share/ga1a-os/current'))
    import ga1a_os
    ga1a_os.__path__.insert(0,str(Path.home()/'.local/share/ga1a-ista/current/ga1a_os'))
    from ga1a_os import ista_resident
    sys.path.append(str(HERE))
    import trial,probe,study,previous,screen
    run(ista_resident,trial,probe,study,previous,screen)
