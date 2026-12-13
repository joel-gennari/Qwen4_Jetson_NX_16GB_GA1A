"""Start Cline CLI with a temporary GA1A-only configuration and loopback bridge."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

import editor


def configure(home, base, key, thinking=True):
    model = 'qwen4' if thinking else 'qwen4-off'
    config = home/'session'
    env = dict(os.environ, HOME=str(home), TMPDIR=str(home), DO_NOT_TRACK='1',
               CLINE_TELEMETRY_DISABLED='1', npm_config_offline='true')
    for name in list(env):
        if name.upper().startswith(('CLINE_API_', 'OPENAI_', 'ANTHROPIC_', 'CLINE_CONFIG_')):
            del env[name]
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
    state = json.loads((config/'data/globalState.json').read_text())
    if state.get('openAiBaseUrl')!=base or any(
            state.get(mode+'ModeApiProvider')!='openai' or state.get(mode+'ModeOpenAiModelId')!=model
            for mode in ('act','plan')):
        raise RuntimeError('Could not verify the local Plan and Act provider.')
    return ['cline','--config',str(config)],env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-thinking',action='store_true',help='Disable answer thinking only.')
    parser.add_argument('--no-idle-review',action='store_true',help='Disable local idle checks')
    args = parser.parse_args()
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        sys.exit('Open a terminal in your project for interactive approvals.')
    with tempfile.TemporaryDirectory() as folder, editor.serve(secrets.token_urlsafe(32),idle=not args.no_idle_review) as api:
        base = f'http://127.0.0.1:{api.server_port}{editor.BASE}'
        cmd, env = configure(Path(folder).resolve(),base,api.key,not args.no_thinking)
        print('GA1A • Check task on • Answer thinking', 'off' if args.no_thinking else 'Short')
        print('Temporary Cline CLI profile. Review every tool request. Session history expires on exit.')
        if not args.no_idle_review:
            print(f'Private Idle review link   {api.review_link}',flush=True)
        return subprocess.call(cmd+['--tui','--plan'],env=env)


if __name__=='__main__':
    sys.exit(main())
