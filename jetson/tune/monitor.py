"""One-second thermal guard for an isolated child process, no root or system writes."""
import argparse
import csv
import os
from pathlib import Path
import signal
import subprocess
import time

def sample():
    zones = {}
    for node in Path('/sys/class/thermal').glob('thermal_zone*/type'):
        label = node.read_text().strip().split('-')[0]
        if label in ('tj','cpu','gpu','soc0','soc1','soc2'):
            zones[label] = int(node.with_name('temp').read_text()) / 1000
    if not {'cpu','gpu','tj'} <= zones.keys() or min(zones.values()) <= 0:
        raise RuntimeError('Missing or invalid thermal sensor')
    ram = next(int(s.split()[1]) for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:')) // 1024
    return time.strftime('%Y-%m-%dT%H:%M:%S%z'),zones['cpu'],zones['gpu'],zones['tj'],max(zones.values()),ram

def check(row):
    if row[4] >= 75 or row[5] < 1200:
        raise RuntimeError('Paused by local experiment budget: '+str(row))

def main():
    p = argparse.ArgumentParser()
    p.add_argument('log')
    p.add_argument('command',nargs=argparse.REMAINDER)
    args = p.parse_args()
    def interrupt(*_):
        raise SystemExit(130)
    signal.signal(signal.SIGTERM,interrupt)
    with open(args.log,'x',newline='') as stream:
        rows = csv.writer(stream,lineterminator='\n')
        rows.writerow(['timestamp','cpu_C','gpu_C','tj_C','max_C','available_MiB'])
        def tick():
            row = sample()
            rows.writerow(row)
            stream.flush()
            check(row)
        tick()
        child = subprocess.Popen(args.command, start_new_session=True)
        try:
            while child.poll() is None:
                tick()
                time.sleep(1)
            tick()
            raise SystemExit(child.returncode)
        finally:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGTERM)
                try:
                    child.wait(15)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid,signal.SIGKILL)
                    child.wait()
if __name__ == '__main__':
    main()
