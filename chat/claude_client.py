"""Isolated Claude Code read-only subprocess for the macOS loopback bridge."""
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
from time import monotonic


PROFILE = r'''(version 1)
(deny default)
(allow process-exec (literal (param "NODE")))
(allow process-fork sysctl-read mach-lookup file-read-metadata)
(allow file-read* (literal "/"))
(allow file-read* file-map-executable
  (subpath "/usr") (subpath "/bin") (subpath "/sbin") (subpath "/System")
  (subpath "/dev") (subpath "/private/var/db/dyld")
  (subpath "/opt/homebrew/Cellar") (subpath "/opt/homebrew/opt")
  (subpath (param "CLI")) (subpath (param "TEMP")))
(allow file-write* (subpath (param "STATE")) (literal "/dev/null"))
(allow network-outbound (remote tcp "localhost:PORT"))
'''


def endpoint(url):
    match = re.fullmatch(r'http://127\.0\.0\.1:([1-9]\d{0,4})', url)
    if not match or not 1024 <= int(match[1]) <= 65535 or int(match[1]) in (8094,18094):
        raise ValueError('Use an isolated loopback test proxy.')
    return match[1]


def start(root, url, key, *, resume=False):
    port = endpoint(url)
    cli = Path(shutil.which('claude') or '').resolve()
    node = Path(shutil.which('node') or '').resolve()
    if cli.name != 'cli.js' or cli.parent.name != 'claude-code' or node.name != 'node':
        raise ValueError('Requires npm Claude Code and Node.')
    state = root/'state'
    project = root/'project'
    for directory in (state, project):
        if resume:
            if directory.is_symlink() or not directory.is_dir():
                raise ValueError('Invalid session directory.')
        else:
            directory.mkdir(mode=0o700)
    profile = root/'client.sb'
    if profile.is_symlink():
        raise ValueError('Invalid profile.')
    profile.write_text(PROFILE.replace('PORT', port))
    command = ['/usr/bin/sandbox-exec', '-D', f'CLI={cli.parent}', '-D', f'TEMP={root}',
               '-D', f'NODE={node}', '-D', f'STATE={state}', '-f', str(profile), str(node), str(cli)]
    env = dict(HOME=str(state), TMPDIR=str(state), PATH='/usr/bin:/bin',
               CLAUDE_CONFIG_DIR=str(state/'config'), OPENSSL_CONF='/dev/null',
               ANTHROPIC_BASE_URL=url, ANTHROPIC_AUTH_TOKEN=key, ANTHROPIC_MODEL='qwen4',
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1', DISABLE_TELEMETRY='1',
               DISABLE_ERROR_REPORTING='1', DISABLE_AUTOUPDATER='1', DISABLE_NON_ESSENTIAL_MODEL_CALLS='1',
               CLAUDE_CODE_MAX_OUTPUT_TOKENS='3072', MAX_THINKING_TOKENS='0',
               NO_COLOR='1', LANG='en_US.UTF-8')
    return command, env, project


def invoke(command, env, project, prompt, session, resume, timeout, allow):
    args = ['-p', '--model', 'qwen4', '--tools', 'Read', '--setting-sources', '',
            '--strict-mcp-config', '--disable-slash-commands', '--permission-mode', 'dontAsk',
            '--output-format', 'json', '--max-turns', '3', '--resume' if resume else '--session-id',
            session]
    # The project contains only this fixture. Enforce the same path in the proxy.
    if allow:
        args.extend(['--allowedTools', 'Read(./fixture.txt)'])
    else:
        args.extend(['--settings',json.dumps({'permissions':{'deny':['Read(./fixture.txt)']}})])
    started = monotonic()
    with subprocess.Popen(command+args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, env=env, cwd=project, start_new_session=True) as proc:
        try:
            raw, _ = proc.communicate(prompt.encode(), timeout=timeout)
        except BaseException as error:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.communicate()
            if not isinstance(error, subprocess.TimeoutExpired):
                raise
            return '', dict(status='timeout', seconds=round(monotonic()-started,3))
    stats = dict(status='cli_error', seconds=round(monotonic()-started,3), exit=proc.returncode)
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        return '', stats
    if not isinstance(result,dict):
        return '', stats
    stats.update(turns=result.get('num_turns'), denied=len(result.get('permission_denials') or []))
    if result.get('session_id') != session:
        return '', dict(stats,status='session_mismatch')
    if proc.returncode or result.get('is_error') or result.get('subtype') != 'success':
        return '', stats
    value = result.get('result')
    if not isinstance(value,str) or not value.strip() or '<think>' in value:
        return '', dict(stats,status='missing_answer')
    return value, dict(stats,status='complete')
