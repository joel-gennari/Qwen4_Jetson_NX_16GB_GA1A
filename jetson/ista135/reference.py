"""Matched IQ1_M package control in an isolated, authenticated 32K slot."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from ga1a_os import engine, headless, terminal
import peer
import trial


def main(out):
    jobs = json.loads((out/'requests.json').read_text())
    if len(jobs) == 4:
        label, arm, penalty = 'matched', 'complete', 0.0
    else:
        label, arm, penalty = 'iq1', 'iq1', 1.5
        trial.require(len(jobs) == 12, 'Missing control jobs')
    trial.require(all(j['arm']==arm and j['penalty']==penalty for j in jobs),'Wrong control jobs')
    with peer.pause_owner(headless) as (folder, check):
        # The owner lease verified both weight sets. Scope the model paths for
        # command creation and process map verification to this one child.
        check()
        pins = engine.entries()
        files = ('models/Qwen4-35B-A3B-UD-IQ1_M-00001-of-00002.gguf','models/ple-IQ4_NL.gguf')
        libs = engine.libraries(peer.ROOT, peer.PORT)
        trial.require(libs == engine.LIBRARIES, 'Expected isolated r6 libraries')
        work = folder/'iq1'
        work.mkdir()
        path = work/'server.log'
        trial.record(dict(router=pins['router/r6/libllama-server-impl.so']))
        with patch.object(peer,'WEIGHTS',{name:pins[name] for name in files}), path.open('xb') as log:
            with peer.running_ista(work, terminal, 32768, ('-lv','4'), log=log,
                                   batch=1024, libraries=libs) as model:
                trial.record(dict(label=label, batch=1024, **trial.stats(work)))
                for i, job in enumerate(jobs):
                    prompt = job.pop('prompt')
                    trial.require(sha256(prompt.encode()).hexdigest()==job['prompt_sha256'],'Prompt changed')
                    answer = trial.ask(model,[trial.user(prompt)],out/f'{i:02}.private',penalty=penalty)
                    trial.record(dict(index=i, **job, **answer))
        stats = dict(label=label,**trial.stats(work),**trial.dispatch(path))
        trial.record(stats)
        trial.require(stats['routes']==stats['coding']==len(jobs)+1 and stats['min_mib']>=1300
                      and stats['max_c']<75,'Dispatch or safety failed')
    trial.record(dict(restored=True))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
