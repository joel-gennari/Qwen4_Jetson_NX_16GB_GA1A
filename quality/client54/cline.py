"""Disposable Cline process restricted to a synthetic project and local test port."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
from quality.clients53.claude import PROFILE, endpoint


def run(base_url, task, followup, fixture, *, timeout=360, key='mock-local-only', before_resume=None):
    port = endpoint(base_url)
    cli = Path(shutil.which('cline') or '').resolve()
    node = Path(shutil.which('node') or '').resolve()
    if cli.name != 'cli.mjs' or cli.parent.parent.name != 'cline' or node.name != 'node':
        raise ValueError('Requires npm Cline and Node')
    with tempfile.TemporaryDirectory(prefix='cline-',dir='/private/tmp') as work:
        root = Path(work)
        state, project = root/'state', root/'project'
        state.mkdir()
        project.mkdir()
        source = project/'fixture.txt'
        source.write_text(fixture)
        profile = root/'cline.sb'
        profile.write_text(PROFILE.replace('PORT',port))
        cmd = ['/usr/bin/sandbox-exec','-D',f'CLI={cli.parent.parent}','-D',f'TEMP={root}',
               '-D',f'NODE={node}','-D',f'STATE={state}','-f',str(profile),str(node),str(cli)]
        env = dict(HOME=str(state),TMPDIR=str(state),PATH='/usr/bin:/bin',DO_NOT_TRACK='1',
                   OPENSSL_CONF='/dev/null',CLINE_TELEMETRY_DISABLED='1',npm_config_offline='true',
                   NO_COLOR='1',LANG='en_US.UTF-8')
        config = state/'config'
        def invoke(*args):
            proc = subprocess.Popen([*cmd,*args],cwd=project,env=env,stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                    start_new_session=True,text=True)
            try:
                output, _ = proc.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL)
                proc.communicate()
                return -1,''
            return proc.returncode,output

        if invoke('--version')[1].strip() != '2.14.0':
            raise RuntimeError('Expected Cline CLI 2.14.0')
        if invoke('auth','--config',str(config),'-p','openai','-b',base_url+'/v1',
                  '-k',key,'-m','qwen4-off')[0]:
            raise RuntimeError('Could not create temporary profile')
        settings = json.loads((config/'data/globalState.json').read_text())
        if settings.get('openAiBaseUrl') != base_url+'/v1' or any(
                settings.get(mode+'ModeApiProvider')!='openai' or
                settings.get(mode+'ModeOpenAiModelId')!='qwen4-off' for mode in ('act','plan')):
            raise RuntimeError('Wrong Cline profile')
        report = dict(first='',resumed='',first_s=None,resumed_s=None)
        ids = []
        for label,prompt in [('first',task),('resumed',followup)]:
            if not prompt:
                break
            if label=='resumed' and before_resume:
                paused = time.monotonic()
                before_resume()
                report['pause_s'] = round(time.monotonic()-paused,3)
            start = time.monotonic()
            code, output = invoke('--config',str(config),'--act','--timeout',str(timeout-5),'--json',
                                  *(['--taskId',ids[0]] if label=='resumed' else []),prompt)
            report[label+'_s'] = round(time.monotonic()-start,3)
            report[label+'_exit'] = code
            events = [json.loads(line) for line in output.splitlines() if line.startswith('{')]
            values = [e.get('text','') for e in events if e.get('say')=='completion_result']
            if source.read_text() != fixture or len(list(project.iterdir()))!=1:
                raise RuntimeError('Unexpected project changes')
            ids = [p.name for p in (config/'data/tasks').glob('*') if p.is_dir()]
            if code or not values or len(ids)!=1:
                break
            report[label] = values[-1].strip()
        return report
