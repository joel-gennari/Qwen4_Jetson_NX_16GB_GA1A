"""Prepare an isolated private run, reusing Round 25's client and guard."""
import json
from pathlib import Path
import shutil
import sys

from quality.direct25.prepare import history


def prepare(dest, prior=None):
    dest.mkdir(mode=0o700)
    if prior:
        jobs = history(prior)
    else:
        from quality.adaptive29.cases import fresh
        jobs = fresh()
    (dest/'requests.json').write_text(json.dumps(list(jobs))+'\n')
    shutil.copyfile(Path(__file__).with_name('sweep.py'), dest/'sweep.py')
    client = Path('quality/direct25/client.py').read_text()
    anchor = "generation_ms=timings['predicted_ms'],"
    if client.count(anchor) != 1:
        raise ValueError('Unexpected client')
    (dest/'client.py').write_text(client.replace(anchor, """prompt_ms=timings['prompt_ms'], batch=timings['qwen4_prompt_batch'],
                        largest=timings['qwen4_prompt_peak'], chunks=timings['qwen4_prompt_chunks'],
                        """ + anchor))
    run = Path('quality/switch24/run').read_text().replace('"$d/client.py" lab', '"$d/sweep.py"')
    if 'sweep.py' not in run:
        raise ValueError('Unexpected runner')
    if not prior:
        shutil.copyfile(Path(__file__).with_name('probes.py'), dest/'probes.py')
        anchor = '            exit 0'
        if run.count(anchor) != 1:
            raise ValueError('Unexpected exit')
        run = run.replace(anchor, '            python3 -B "$d/probes.py" >"$out/probes.json"\n' + anchor)
    (dest/'run').write_text(run)


if __name__ == '__main__':
    prepare(*map(Path, sys.argv[1:]))
