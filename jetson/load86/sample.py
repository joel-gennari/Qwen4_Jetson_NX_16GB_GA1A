"""Record private device samples against the Round 73 client's monotonic clock."""
import json
from pathlib import Path
import subprocess
import sys
from threading import Thread
from time import monotonic

GPU = Path('/sys/class/devfreq/17000000.gpu/cur_freq')


def record(stream, path):
    with path.open('x') as output:
        for line in stream:
            stamp = monotonic()
            print(stamp, int(GPU.read_text()), line.strip(), file=output, flush=True)


def run(directory, engine, block, log):
    import client
    import measure

    generate = client.generate
    with log.with_suffix('.windows').open('x') as windows:
        def timed(body, server_log):
            start = monotonic()
            answer, row = generate(body, server_log)
            print(json.dumps([start, monotonic()]), file=windows, flush=True)
            return answer, row

        client.generate = timed
        with subprocess.Popen(['stdbuf', '-oL', 'tegrastats', '--interval', '250'],
                              stdout=subprocess.PIPE, text=True) as sampler:
            reader = Thread(target=record, args=(sampler.stdout, log.with_suffix('.samples')))
            reader.start()
            try:
                measure.run(directory, engine, block, log)
                if sampler.poll() is not None or not reader.is_alive():
                    raise RuntimeError('Sampling interrupted')
            finally:
                sampler.terminate()
                reader.join()


if __name__ == '__main__':
    run(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4]))
