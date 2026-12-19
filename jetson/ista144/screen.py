"""Detached paired blocks with exclusive resident lease and automatic restoration."""
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ORDER = ((32,64),(64,32),(32,64))


def run(r, trial, probe, study):
    blocks = json.loads((HERE/'jobs.json').read_text())
    s = r.s
    with r.lock(r.h.STATE/r.SWITCH):
        r.stop_idle()
        try:
            with r.lock(s.ROOT/'runs/lock'), tempfile.TemporaryDirectory(dir=s.ROOT/'runs') as folder:
                r.environment_clear()
                _, opts, _, libs = r.settings(Path(folder))
                for i, sizes in enumerate(ORDER):
                    for k in sizes:
                        r.environment_clear()
                        work = HERE/f'{i}-{k}'
                        work.mkdir()
                        log = work/'server.log'
                        cache, batch = ('f16',512) if k==32 else ('q8_0',256)
                        flags = (*opts,'-ctk',cache,'-ctv',cache,'-lv','4')
                        with log.open('xb') as stream, s.running_ista(
                                work,r.terminal,k*1024,flags,log=stream,batch=batch,libraries=libs) as model:
                            trial.record(dict(block=i,k=k,cache=cache,batch=batch,**probe.stats(work)))
                            for job in blocks[i]:
                                name = job['name']
                                budget = job['budget']
                                request = dict(job,limit=1024 if budget==512 else 5120,penalty=0.0)
                                row = study.ask(model,request,work/(name+'.private'))
                                trial.record(dict(block=i,k=k,name=name,**row))
                        (work/'key').unlink(missing_ok=True)
                        info = dict(**probe.stats(work),**probe.dispatch(log))
                        trial.record(dict(block=i,k=k,**info))
                        trial.require(info['min_mib']>=1300 and info['max_c']<75 and
                                      info['routes']==info['coding']==len(blocks[i])+1 and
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
