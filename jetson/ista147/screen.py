"""Detached paired blocks with exclusive resident lease and automatic restoration."""
from hashlib import sha256
from unittest.mock import patch
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ORDER = ((128,64),(64,128),(128,64))


def flags(opts,k,fast=False):
    if k not in (64,128) or opts[0]!='-ot' or '(33|38|39)' not in opts[1] or tuple(opts[2:]) != (
            '--ctx-checkpoints','2','-ctk','q8_0','-ctv','q8_0'):
        raise ValueError('Unexpected resident profile')
    if fast and k!=128:
        raise ValueError('Fast screen only targets 128K')
    mapped = '(32|36|33|38|39)' if fast else '(32|35|36|33|38|39)'
    placement = opts[1] if k==64 else opts[1].replace('(33|38|39)',mapped)
    return ('-ot',placement,*opts[2:],'-lv','4')


def recall(model, trial, probe, label, s):
    # Only this client needs to wait beyond 480 seconds for the initial prompt.
    connect = s.HTTPConnection
    def long_connection(*args, **kwargs):
        if kwargs.get('timeout') == 480:
            kwargs['timeout'] = 1500
        return connect(*args, **kwargs)
    with patch.object(s,'HTTPConnection',long_connection):
        n = probe.fit(model)
        for kind,code in [('fresh','BLUE'),('edit','GOLD'),('repeat','GOLD')]:
            row = trial.ask(model,[trial.user(probe.source(n,code))],reuse=kind!='fresh')
            expected = sha256(('RED JADE '+code).encode()).hexdigest()
            trial.record(dict(**label,kind=kind,exact=row['sha256']==expected,**row))
            trial.require(model.context-1072 <= row['tokens'] <= model.context-1024,'Size')



def run(r, trial, probe, study):
    blocks = json.loads((HERE/'jobs.json').read_text())
    fast = (HERE/'five').exists()
    plan = ((128,),)*3 if fast else ORDER
    s = r.s
    r.h.check_board()
    s.verify_files(r.engine)
    with r.lock(r.h.STATE/r.SWITCH):
        r.stop_idle()
        try:
            with r.lock(s.ROOT/'runs/lock'), tempfile.TemporaryDirectory(dir=s.ROOT/'runs') as folder:
                r.environment_clear()
                _, opts, batch, libs = r.settings(Path(folder), "ista64")
                for i, sizes in enumerate(plan):
                    for k in sizes:
                        r.environment_clear()
                        work = HERE/f'{i}-{k}'
                        work.mkdir()
                        log = work/'server.log'
                        long_test = i==2 and k==128
                        cache = 'q8_0'
                        trial.require(batch==256,'Batch')
                        with log.open('xb') as stream, s.running_ista(
                                work,r.terminal,k*1024,flags(opts,k,fast),log=stream,batch=batch,libraries=libs) as model:
                            trial.record(dict(block=i,k=k,cache=cache,batch=batch,**probe.stats(work)))
                            responses = []
                            for job in blocks[i]:
                                name = job['name']
                                budget = job['budget']
                                request = dict(job,limit=1024 if budget==512 else 5120,penalty=0.0)
                                row = study.ask(model,request,work/(name+'.private'))
                                responses.append(row)
                                trial.record(dict(block=i,k=k,name=name,**row))
                            if long_test:
                                recall(model,trial,probe,dict(block=i,k=k),s)
                        (work/'key').unlink(missing_ok=True)
                        info = dict(**probe.stats(work),**probe.dispatch(log))
                        trial.record(dict(block=i,k=k,**info))
                        trial.require(info['min_mib']>=1300 and info['max_c']<75 and
                                      info['routes']==info['coding']==len(blocks[i])+1+3*long_test and
                                      info['four_rows'] and info['graph_hits']>0,'Guard or dispatch')
                        if fast and i==0:
                            rate = 1000*sum(x['generated'] for x in responses)/sum(x['gen_ms'] for x in responses)
                            if rate < 0.95*33.310255080694944:
                                trial.record(dict(stop='speed',rate=rate))
                                return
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
    import trial, probe, study
    run(ista_resident,trial,probe,study)
