"""Detached paired blocks with exclusive resident lease and automatic restoration."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
TYPES = {'keys':('f16','q8_0'), 'values':('q8_0','f16'), 'full':('f16','f16')}


def orders(profile):
    if profile == 'mixed':
        return (('keys','values'),('values','keys'),('keys','values'))
    if profile == 'capacity':
        return (('values','full'),('full','values'),('values','full'))
    raise ValueError('Unsupported trial')


def settings(profile, arm, opts):
    if profile == 'mixed':
        return 32,512,opts
    extra = {'values':'32', 'full':'32|35|36'}[arm]
    if not (opts[0]=='-ot' and '(33|38|39)' in opts[1]):
        raise ValueError('Placement changed')
    placement = opts[1].replace('(33|38|39)',f'({extra}|33|38|39)')
    return 64,384,('-ot',placement,*opts[2:])


def recall(model, trial, probe, label):
    n = probe.fit(model)
    for kind,code in [('fresh','BLUE'),('edit','GOLD'),('repeat','GOLD')]:
        row = trial.ask(model,[trial.user(probe.source(n,code))],reuse=kind!='fresh')
        expected = sha256(('RED JADE '+code).encode()).hexdigest()
        trial.record(dict(**label,kind=kind,**row))
        trial.require(row['finish']=='stop' and row['sha256']==expected and row['tokens']==64481,'Recall')
        trial.require(kind=='fresh' or row['cached']>=row['tokens']-512,'Prefix reuse')


def run(r, trial, probe, study):
    blocks = json.loads((HERE/'jobs.json').read_text())
    profile = (HERE/'profile').read_text()
    s = r.s
    with r.lock(r.h.STATE/r.SWITCH):
        r.stop_idle()
        try:
            with r.lock(s.ROOT/'runs/lock'), tempfile.TemporaryDirectory(dir=s.ROOT/'runs') as folder:
                r.environment_clear()
                _, opts, _, libs = r.settings(Path(folder))
                for i, sizes in enumerate(orders(profile)):
                    for arm in sizes:
                        k, batch, options = settings(profile,arm,opts)
                        label = dict(block=i,k=k,batch=batch,arm=arm)
                        long_test = i==2 and k==64
                        r.environment_clear()
                        work = HERE/f'{i}-{arm}'
                        work.mkdir()
                        log = work/'server.log'
                        key, value = TYPES[arm]
                        flags = (*options,'-ctk',key,'-ctv',value,'-lv','4')
                        with log.open('xb') as stream, s.running_ista(
                                work,r.terminal,k*1024,flags,log=stream,batch=batch,libraries=libs) as model:
                            trial.record(dict(**label,key=key,value=value,**probe.stats(work)))
                            for job in blocks[i]:
                                name = job['name']
                                budget = job['budget']
                                request = dict(job,limit=1024 if budget==512 else 5120,penalty=0.0)
                                row = study.ask(model,request,work/(name+'.private'))
                                trial.record(dict(**label,name=name,**row))
                            if long_test:
                                trial.record(dict(**label,coding_stats=probe.stats(work)))
                                recall(model,trial,probe,label)
                        (work/'key').unlink(missing_ok=True)
                        info = dict(**probe.stats(work),**probe.dispatch(log))
                        trial.record(dict(**label,**info))
                        trial.require(info['min_mib']>=1300 and info['max_c']<75 and
                                      info['routes']==info['coding']==len(blocks[i])+1+3*long_test and
                                      info['four_rows'] and info['graph_hits']>0,'Guard or dispatch')
        finally:
            r.start()
            trial.record(dict(restored=True))


if __name__ == '__main__':
    sys.path.insert(0,str(Path.home()/'.local/share/ga1a-os/current'))
    import ga1a_os
    ga1a_os.__path__.insert(0,str(Path.home()/'.local/share/ga1a-ista/current/ga1a_os'))
    from ga1a_os import ista_resident
    sys.path.append(str(HERE))
    import trial, probe, study
    run(ista_resident,trial,probe,study)
