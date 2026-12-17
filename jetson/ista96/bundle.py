"""Package the public schedule without exporting private tests or references."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

from jetson.ista96.repairs import CASES
from jetson.speed70.report import GROUPS
from jetson.speed71.bundle import groups
from jetson.speed71.report import EDITS
from quality.repair62.speed import jobs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNTIME = ('qwen4', 'serve', 'tune/monitor.py', 'bench.py', 'profile.boost72', 'boost72.sha256')
BIN = """7e57db7ca8960c4fd9c83fabc3378d48ca537d9346e3fd8463c454710f2de331  llama.cpp/build/bin/llama-server
08f97efef5e654376381ba7e0a3bb911a6bde7f4d69a8b77ae7f980fb5136295  llama.cpp/build/bin/libggml-cuda.so.1.2.0
f376bddf4e6236ea0c7cc20230bcbd8f84415bea8c8a0b5fe6beef434eebf875  llama.cpp/build/bin/libllama-common.so.1.1.1
f23b022334605173591a31588137159c41c0ae605bccf6ba0daf191660834116  llama.cpp/build/bin/libllama.so.1.1.1
0effb735e93800f55c70692075c8f7e29c54407ec2e486ba0e587a9e57640f05  llama.cpp/build/bin/libllama-server-impl.so
827610cccec259398b11feb38ae3eb925ca2a3e66e4b0a55819273a5baa33ea6  router/r88/libllama-server-impl.so
"""


def schedule():
    controls = {j['task'][0]: j['task'] for group in groups() for j in group}
    blocks = []
    for i, (old, new, edit) in enumerate(zip(*GROUPS, EDITS, strict=True)):
        requests = [controls[k] for k in (old, new, edit)]
        requests.extend([c.id, c.prompt, 768, None] for c in CASES[i::3])
        blocks.append(requests)
    return dict(blocks=blocks, probes=[[j['id'], j['prompt'], 192, None] for j in jobs()])


def manifest(root, paths):
    return ''.join(f'{sha256((root/p).read_bytes()).hexdigest()}  {p}\n' for p in sorted(paths))


def build(out):
    out.mkdir(mode=0o700)
    for name in ('run', 'trial.py', 'weights.sha256'):
        shutil.copyfile(HERE/name, out/name)
    (out/'tasks.json').write_text(json.dumps(schedule()))
    (out/'runtime.sha256').write_text(manifest(ROOT/'jetson', RUNTIME)+BIN)
    controls = (ROOT/'snapshots/2026-12-12-boost/weights.sha256').read_text()
    (out/'control.sha256').write_text(controls +
        '6105d5449d575c797247cd624b72fe8c36f5507d371285ce1036a902edb8b4ca  models/dflash-Qwen4-35B-A3B-Q4_K_M.gguf\n')
    (out/'inputs.sha256').write_text(manifest(out, [p.name for p in out.iterdir()]))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
