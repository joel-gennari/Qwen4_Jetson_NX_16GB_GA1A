"""Read the active Orin NX 16 GB power table. No privileged commands or writes."""
from pathlib import Path
import re
import subprocess
import sys

# Fixed commands only. Do not send chat text, checkout paths or a requested mode.
PROBE = r'''set -eu
export LC_ALL=C
grep -aq 'nvidia,p3767-0000' /proc/device-tree/compatible
/usr/sbin/nvpmodel -q
gpu=/sys/class/devfreq/17000000.gpu
cat "$gpu/min_freq" "$gpu/max_freq" "$gpu/available_frequencies"
cat /sys/devices/platform/gpu.0/tpc_pg_mask
for zone in /sys/class/thermal/thermal_zone*; do
    label=$(cat "$zone/type" 2>/dev/null) || continue
    case "$label" in
        tj-thermal|gpu-thermal) echo "$label $(cat "$zone/temp" 2>/dev/null || true)" ;;
    esac
done
if systemctl is-active --quiet nvfancontrol 2>/dev/null; then echo fan-active; fi
grep -E '^(< POWER_MODEL |TPC_POWER_GATING TPC_PG_MASK |GPU MAX_FREQ )' /etc/nvpmodel.conf
'''
SSH = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5',
       '-o', 'ClearAllForwardings=yes', 'jetson', '/bin/sh -s']


def parse(text):
    mode, number, minimum, maximum, steps, mask, *lines = text.strip().splitlines()
    if not mode.startswith('NV Power Mode: '):
        raise ValueError('Unexpected nvpmodel output')
    name = mode.removeprefix('NV Power Mode: ').strip()
    low, high = int(minimum), int(maximum)
    peak = max(map(int, steps.split()))
    if not 0 <= low <= high <= peak or not high:
        raise ValueError('Inconsistent GPU limits')
    table = {}
    readings = {}
    fan = 'Fan controller unconfirmed'
    for line in lines:
        if line.startswith(('tj-thermal ', 'gpu-thermal ')):
            label, _, value = line.partition(' ')
            if value.isdigit() and 0 < int(value) < 150000:
                readings[label] = f'{int(value)/1000:.1f} °C'
        elif line == 'fan-active':
            fan = 'Fan controller active'
        elif line.startswith('<'):
            match = re.fullmatch(r'< POWER_MODEL ID=(\d+) NAME=([A-Z0-9_]+) >', line.strip())
            if not match or match[1] in table:
                raise ValueError('Unknown mode table')
            entry = table[match[1]] = dict(name=match[2])
        elif table and line.startswith('TPC_POWER_GATING TPC_PG_MASK '):
            entry['mask'] = int(line.split()[-1])
        elif table and line.startswith('GPU MAX_FREQ '):
            limit = int(line.split()[-1])
            entry['gpu'] = peak if limit == -1 else limit
        else:
            raise ValueError('Unknown mode field')
    current = table[number.strip()]
    if name != current['name'] or int(mask) != current['mask']:
        raise ValueError('Power mode and live GPU mask disagree')
    same = [row['name'] for row in table.values() if row['mask'] == current['mask']]
    if any(row['gpu'] <= 0 for row in table.values()):
        raise ValueError('Unknown GPU frequency')
    notes = []
    if high == peak:
        notes.append('This image already allows its highest GPU clock in the current mode.')
    if 'MAXN_SUPER' not in [row['name'] for row in table.values()]:
        notes.append('Super is absent from the active power table.')
    if low == high:
        notes.append('GPU minimum and maximum are equal. Check for locked clocks before testing changes.')
    notes.append('Switching modes affects the entire board and may require a reboot.')
    thermal = ' · '.join([f"Junction {readings.get('tj-thermal', 'unavailable')}",
                          f"GPU {readings.get('gpu-thermal', 'unavailable')}", fan])
    return dict(mode=name, ceiling=f'{high/1e6:g} MHz', thermal=thermal,
                modes=[f"{row['name']} · {row['gpu']/1e6:g} MHz" for row in table.values()],
                same_mask=same, notes=notes)


def read(remote=False):
    try:
        output = subprocess.run(SSH if remote else ['/bin/sh', '-s'], input=PROBE, text=True,
                                capture_output=True, check=True, timeout=10)
        return parse(output.stdout)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        raise RuntimeError('Could not verify Jetson power status. Check the connection and Orin NX configuration.') from None


def local_reader():
    return read if Path('/usr/sbin/nvpmodel').is_file() else None


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ssh', action='store_true', help='Read from the configured jetson SSH alias')
    try:
        data = read(parser.parse_args().ssh)
    except RuntimeError as error:
        sys.exit(str(error))
    print(f"Jetson power · {data['mode']} · {data['ceiling']} GPU ceiling · read only")
    print(data['thermal'])
    print('Installed modes and GPU limits')
    for row in data['modes']:
        print('  ' + row)
    print('Same GPU mask as current mode · ' + ', '.join(data['same_mask']))
    print(*data['notes'], sep='\n')
