"""Read-only workstation and Jetson checks. No generation, file listing or update check."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys


CLIENT_VERSION = '1.3.0'

# Run only this fixed program over SSH. Credentials remain inside the installed
# terminal on the Jetson. No project path or prompt goes to the probe.
_PROBE = b"""
import json
from pathlib import Path
import sys

report = dict(python='.'.join(map(str, sys.version_info[:3])))
try:
    for line in Path('/proc/meminfo').read_text().splitlines():
        field, _, value = line.partition(':')
        if field in ('MemAvailable', 'MemTotal'):
            report[field] = int(value.split()[0]) // 1024
except (OSError, ValueError, IndexError):
    pass
for node in Path('/sys/class/thermal').glob('thermal_zone*/type'):
    try:
        name = node.read_text().strip().split('-')[0]
        if name in ('cpu','gpu','tj'):
            report[name] = int(node.with_name('temp').read_text())
    except (OSError, ValueError):
        pass

root = Path.home()/'.local/share/ga1a-os/current'
if (root/'ga1a_os/__init__.py').is_file():
    sys.path.insert(0, str(root))
    try:
        from ga1a_os import updates
        report['version'] = updates.current()
        import ga1a_os
        addon = Path.home()/'.local/share/ga1a-ista/current/ga1a_os'
        if (addon/'ista_resident.py').is_file():
            ga1a_os.__path__.insert(0, str(addon))
        from ga1a_os import headless, terminal
    except Exception:
        pass
    else:
        try:
            if (headless.STATE/'access.json').is_file():
                info = headless.session(headless.STATE)
                if isinstance(info, dict) and info.get('profile') in ('ista32', 'ista64'):
                    from ga1a_os import ista_resident
                    model = ista_resident.attach()
                    report.update(context=model.context, gateway=True, ista=True, sleeping=False)
                else:
                    models = json.loads(b''.join(terminal.request(info, '/models')))
                    report['gateway'] = any(m['id'] == 'qwen4-off' for m in models['data'])
        except Exception:
            pass
        try:
            if not report.get('ista') and headless.get(8094, 'health', timeout=2).get('status') == 'ok':
                props = headless.get(8094, 'props', timeout=2)
                report['context'] = int(props['default_generation_settings']['n_ctx'])
                report['sleeping'] = bool(props.get('is_sleeping'))
        except Exception:
            pass
print(json.dumps(report))
"""


def _project():
    from ga1a_os import folder_trust
    from ga1a_os.workspace import Workspace

    try:
        folder = Path.cwd().resolve(strict=True)
        if folder_trust.protected(folder, Path.home().resolve()):
            return 'Chat only (protected)'
        if folder_trust.Grant(Workspace(folder)).saved():
            return 'Trusted'
        return 'Ask on launch'
    except (OSError, RuntimeError, ValueError):
        return 'Cannot verify folder trust'


def _ssh():
    ssh = (str(Path(os.environ['SystemRoot'])/'System32/OpenSSH/ssh.exe')
           if os.name == 'nt' else '/usr/bin/ssh')
    return [ssh, '-T', '-o', 'StrictHostKeyChecking=yes', '-o', 'BatchMode=yes',
            '-o', 'ConnectTimeout=5', '-o', 'ClearAllForwardings=yes',
            'jetson', 'exec python3 -IB -']


def ready():
    """Bounded, authenticated presence check for optional workstation tasks."""
    try:
        report = _check(False, timeout=1.2)
        if (report.get('ista') is True and report.get('gateway') is True
                and report.get('sleeping') is False and report.get('context') in (32768, 65536)):
            print('ready')
            return 0
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    print('unavailable')
    return 1


def _check(local, *, timeout=15):
    args = [sys.executable, '-IB', '-'] if local else _ssh()
    result = subprocess.run(args, input=_PROBE, cwd=Path.home(), timeout=timeout,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True)
    report = json.loads(result.stdout)
    if not isinstance(report, dict):
        raise ValueError
    return report


def _version(value):
    if isinstance(value, str) and re.fullmatch(r'[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}', value):
        return value
    return 'unknown'


def _number(value):
    return value if type(value) is int and 0 < value < 2**31 else 0


def run(project=None, *, local=False):
    """Print a content-free summary and return a shell status."""
    if not local:
        python = '.'.join(map(str, sys.version_info[:3]))
        print(f'  Workstation  GA1A {CLIENT_VERSION}  ·  Python {python}')
        project = _project() if project is None else project
        print('  Project      '+project, flush=True)
    try:
        report = _check(local)
    except (OSError, subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
        if local:
            print('  Jetson       Local check failed. Check Python and the owner installation.')
        elif isinstance(exc, subprocess.CalledProcessError) and exc.returncode != 255:
            print('  Jetson       Probe failed. Check Python 3.10+ on the Jetson.')
        elif isinstance(exc, FileNotFoundError):
            print('  Jetson       Install the OpenSSH client on this computer.')
        elif isinstance(exc, subprocess.TimeoutExpired):
            print('  Jetson       Timed out. Check ssh jetson and retry when the model is ready.')
        else:
            print('  Jetson       SSH unavailable. Check power and network, then try ssh jetson.')
            print('               Verify the host key and key-based login for the jetson alias.')
        return 1
    except (ValueError, RecursionError):
        print('  Jetson       Unexpected response. Check the owner installation.')
        return 1

    # Render only known fields. Never relay shell output, raw errors or server strings.
    version = _version(report.get('version'))
    remote_py = _version(report.get('python'))
    location = 'Local' if local else 'SSH connected'
    print(f'  Jetson       {location}  ·  GA1A OS {version}  ·  Python {remote_py}')
    gateway = report.get('gateway') is True
    print('  Gateway      '+('Ready' if gateway else 'Unavailable'))
    context = _number(report.get('context'))
    model = 'Sleeping (wakes on send)' if report.get('sleeping') is True else 'Ready'
    if report.get('ista') is True:
        model = 'ISTA resident · '+model
    print('  Model        '+(f'{model}  ·  {context:,} context' if context else 'Unavailable'))
    free, total = (_number(report.get(k)) for k in ('MemAvailable','MemTotal'))
    print('  Jetson RAM   '+(f'{free:,} of {total:,} MiB available' if free and total else 'Unknown'))
    sensors = []
    for name in ('cpu', 'gpu', 'tj'):
        value = _number(report.get(name))
        if 0 < value < 200000:
            sensors.append(f'{name.upper()} {value/1000:.1f} °C')
    print('  Temperature  '+('  ·  '.join(sensors) or 'Unknown'))
    if version == 'unknown':
        print('  Check the GA1A OS installation on the Jetson.')
    elif not gateway or not context:
        print('  Check the Jetson model and owner gateway. Retry after startup.')
    elif project != 'Cannot verify folder trust':
        return 0
    return 1
