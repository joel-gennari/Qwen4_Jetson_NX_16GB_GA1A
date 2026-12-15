"""Build the self-contained paired read trial in a new private directory."""
import hashlib
from pathlib import Path
import shutil
import sys


def prepare(dest):
    dest.mkdir(mode=0o700)
    files = {
        'transport.py': 'quality/review27/client.py',
        'boost.sha256': 'jetson/boost.sha256',
        'monitor.py': 'jetson/tune/monitor.py',
        'run': 'quality/decomp45/run',
        'client.py': 'quality/tool_reads/trial.py',
    }
    modules = ('editor request_usage cline_review idle_checks idle_review review_session '
               'review_transport model_review clarification shared_work early specialists '
               'design_route boost_request')
    for name in modules.split():
        files[f'chat/{name}.py'] = f'chat/{name}.py'
    for name in ('solve', 'calculator'):
        files[f'quality/calculation51/{name}.py'] = f'quality/calculation51/{name}.py'
    with (dest/'inputs.sha256').open('x') as out:
        for name, src in sorted(files.items()):
            target = dest/name
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src, target)
            print(hashlib.sha256(target.read_bytes()).hexdigest(), name, sep='  ', file=out)


if __name__ == '__main__':
    prepare(Path(sys.argv[1]))
