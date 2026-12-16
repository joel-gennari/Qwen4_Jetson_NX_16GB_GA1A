"""Start Cline with a fresh GA1A-only configuration and optional named task history."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import select
import socket
import subprocess
import sys
import tempfile

import editor

TASK_FILES = ('api_conversation_history.json', 'ui_messages.json', 'task_metadata.json')


def configure(home, base, key, thinking=True, *, interactive=False):
    model = 'qwen4' if thinking else 'qwen4-off'
    config = home/'session'
    env = {k:v for k,v in os.environ.items()
           if not k.upper().startswith(('CLINE_', 'OPENAI_', 'ANTHROPIC_'))}
    env.update(HOME=str(home), TMPDIR=str(home), DO_NOT_TRACK='1',
               CLINE_TELEMETRY_DISABLED='1', npm_config_offline='true')
    # Keep even a user-configured network proxy away from the loopback key and prompts.
    env['no_proxy'] = env['NO_PROXY'] = 'localhost,127.0.0.1,::1'
    def run(*args):
        return subprocess.run(['cline',*args],cwd=home,env=env,capture_output=True,text=True,
                              stdin=subprocess.DEVNULL,timeout=30)
    if run('--version').stdout.strip()!='2.14.0':
        raise RuntimeError('This isolated profile has been tested with Cline CLI 2.14.0 only.')
    result = run('auth','--config',str(config),'-p','openai','-b',base,'-k',key,'-m',model)
    if result.returncode:
        raise RuntimeError('Could not initialize temporary Cline profile.')
    settings = config/'data/globalState.json'
    if interactive:
        # Cline otherwise enables some approvals by default in a fresh home.
        state = json.loads(settings.read_text())
        state['autoApprovalSettings'] = dict(version=2, enabled=False, favorites=[],
            maxRequests=20, enableNotifications=False, actions=dict.fromkeys(
                ('readFiles','readFilesExternally','editFiles','editFilesExternally',
                 'executeSafeCommands','executeAllCommands','useBrowser','useMcp'),False))
        settings.write_text(json.dumps(state))
    state = json.loads(settings.read_text())
    auth = json.loads((config/'data/secrets.json').read_text())
    if interactive:
        approval = state['autoApprovalSettings']
        if approval['enabled'] is not False or any(approval['actions'].values()):
            raise RuntimeError('Could not disable automatic tool approvals.')
    if auth.get('openAiApiKey')!=key or state.get('openAiBaseUrl')!=base or any(
            state.get(mode+'ModeApiProvider')!='openai' or state.get(mode+'ModeOpenAiModelId')!=model
            for mode in ('act','plan')):
        raise RuntimeError('Could not verify the local Plan and Act provider.')
    return ['cline','--config',str(config)],env


def read_json(path):
    if path.resolve()!=path or not path.is_file() or path.stat().st_nlink!=1:
        raise ValueError('Expected a local, unlinked Cline file.')
    return json.loads(path.read_text())


def task_ids(history, project):
    ids = []
    if not isinstance(history,list):
        raise ValueError('Invalid task list.')
    for row in history:
        if (not isinstance(row,dict) or row.get('cwdOnTaskInitialization')!=str(project) or
                not isinstance(row.get('id'),str) or not re.fullmatch('[0-9]{1,32}',row['id']) or
                row['id'] in ids):
            raise ValueError('Invalid task ID or different project folder.')
        ids.append(row['id'])
    return ids


def restore(data, path, project, selected):
    if not path.is_file() or path.stat().st_mode & 0o077 or path.stat().st_uid!=os.getuid():
        raise ValueError('Expected a private save for the current folder.')
    saved = read_json(path)
    if saved['project']!=str(project):
        raise ValueError('Expected a private save for the current folder.')
    ids = task_ids(saved['history'],project)
    if selected is None and len(ids)==1:
        selected = ids[0]
    if selected not in ids:
        raise ValueError('Choose --task-id from the saved task IDs '+', '.join(ids))
    for identifier in ids:
        folder = data/'tasks'/identifier
        folder.mkdir(parents=True)
        for name in TASK_FILES:
            (folder/name).write_text(json.dumps(saved['tasks'][identifier][name]))
    (data/'state').mkdir(exist_ok=True)
    (data/'state/taskHistory.json').write_text(json.dumps(saved['history']))
    return ['--taskId',selected]


@contextmanager
def task_history(home, project, name, *, resume=False, selected=None):
    """Copy only task data into a fresh CLI profile. Never restore settings or credentials."""
    if name is None:
        yield []
        return
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',name):
        raise ValueError('Use a short name with letters, digits, hyphens and underscores.')
    project = project.resolve()
    base = Path.home().resolve()/'.local/share/qwen4/cline'
    directory = base/hashlib.sha256(os.fsencode(project)).hexdigest()
    if (directory.resolve()!=directory or project in directory.parents or project==directory or
            any((p/'.git').exists() for p in (directory,*directory.parents))):
        raise ValueError('Cline history must stay outside checkouts and linked folders.')
    for folder in (base,directory):
        folder.mkdir(parents=True,mode=0o700,exist_ok=True)
        if folder.stat().st_mode & 0o077 or folder.stat().st_uid!=os.getuid():
            raise ValueError('Use an owner-only Cline history directory.')
    path = directory/(name+'.json')
    data = home/'session/data'
    with os.fdopen(os.open(directory/'.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600),'r+') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another named session is open in this project.') from None
        if not resume and (path.exists() or path.is_symlink()):
            raise ValueError('Name already saved. Use --resume or a different name.')
        yield restore(data,path,project,selected) if resume else []
        index = data/'state/taskHistory.json'
        history = read_json(index) if index.exists() else []
        ids = task_ids(history,project)
        if not ids:
            print('No tasks recorded. Saved history was not updated.')
            return
        tasks = {i:{f:read_json(data/'tasks'/i/f) for f in TASK_FILES} for i in ids}
        content = json.dumps(dict(project=str(project),history=history,tasks=tasks))
        if read_json(data/'secrets.json')['openAiApiKey'] in content:
            raise ValueError('Refusing to archive a task containing the bridge key.')
        with tempfile.NamedTemporaryFile(dir=directory,mode='w',delete=False) as out:
            try:
                out.write(content)
                out.flush()
                os.fsync(out.fileno())
                os.replace(out.name,path)
            finally:
                Path(out.name).unlink(missing_ok=True)
        print('Saved Cline task IDs',', '.join(ids))


@contextmanager
def model_tunnel(enabled):
    """Own the loopback forward for this CLI session only."""
    if not enabled:
        yield 8094
        return
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    # Wait for our own SSH process to confirm a successful bind and healthy model.
    # Do not accept a listener left behind by another application.
    cmd = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
           '-o', 'ControlPath=none', '-o', 'ExitOnForwardFailure=yes',
           '-o', 'ConnectTimeout=7', '-o', 'ServerAliveInterval=10',
           '-L', f'127.0.0.1:{port}:127.0.0.1:8094', 'jetson',
           'curl --noproxy "*" -fsS --max-time 4 http://127.0.0.1:8094/health >/dev/null '
           '&& echo ready && exec cat >/dev/null']
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            if (not select.select([proc.stdout], [], [], 15)[0]
                    or proc.stdout.readline() != b'ready\n' or proc.poll() is not None):
                raise RuntimeError('Check ssh jetson and the running model. Cline did not start.')
            yield port
        finally:
            if proc.poll() is None:
                proc.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jetson', action='store_true',
                        help='Open a temporary SSH forward to the running Jetson model.')
    parser.add_argument('--no-thinking',action='store_true',help='Disable answer thinking only.')
    parser.add_argument('--no-idle-review',action='store_true',help='Disable local idle checks')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--save',metavar='NAME',help='Save task history privately on exit, without encryption.')
    mode.add_argument('--resume',metavar='NAME',help='Reopen saved tasks from this project folder.')
    parser.add_argument('--task-id',help='Choose a saved task when several are available.')
    args = parser.parse_args()
    if args.task_id is not None and args.resume is None:
        parser.error('--task-id requires --resume')
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        sys.exit('Open a terminal in your project for interactive approvals.')
    if args.jetson and Path.cwd() in (Path.home().resolve(), Path('/')):
        sys.exit('Change into a trusted project folder before starting Cline.')
    with model_tunnel(args.jetson) as port, tempfile.TemporaryDirectory() as folder, \
            editor.serve(secrets.token_urlsafe(32),model_port=port,idle=not args.no_idle_review) as api:
        base = f'http://127.0.0.1:{api.server_port}{editor.BASE}'
        home = Path(folder).resolve()
        cmd, env = configure(home,base,api.key,not args.no_thinking,interactive=True)
        print('GA1A • Check task on • Answer thinking', 'off' if args.no_thinking else 'Short')
        name = args.resume if args.resume is not None else args.save
        with task_history(home,Path.cwd(),name,resume=args.resume is not None,selected=args.task_id) as extra:
            print('Review every tool request.','Task history expires on exit.' if name is None else
                  'Saved task history includes project data and is unencrypted.')
            print(f'Private usage and review link   {api.review_link}',flush=True)
            if subprocess.call(cmd+['--tui','--plan',*extra],env=env):
                raise RuntimeError('Cline exited unsuccessfully. Saved history was not replaced.')
        return 0


if __name__=='__main__':
    try:
        sys.exit(main())
    except (OSError,KeyError,TypeError,json.JSONDecodeError,subprocess.TimeoutExpired):
        sys.exit('Check the Cline profile and private task files. No history update completed.')
    except (ValueError,RuntimeError) as exc:
        sys.exit(str(exc))
