"""Link the qualified replay specialization into a private copy of the T11 backend."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

from build import ROOT, HERE, PIN, generate
from score import score


def specialize(source):
    probe = generate(source)
    kernel = probe[probe.rindex('template <int S_v, bool KDA'):]
    if kernel not in (HERE/'bench/probe.cu').read_text():
        raise ValueError('Recheck probe source')
    code = source.decode()
    start = code.index('template <bool KDA, bool keep_rs_t, bool replay = false>')
    call = code.index('            ggml_cuda_kernel_launch(gated_delta_net_cuda<128, false, false, replay,', start)
    end = code.index('            return;', call) + len('            return;')
    branch = code[call:end].replace('gated_delta_net_cuda<', 'five_blocks<')
    return code[:start]+kernel+code[start:call]+'''
            if constexpr (replay) {
                if (H == 32 && n_seqs == 1 && n_tokens <= 4 && num_warps == 4 &&
                    rep.keep && rep.st[0] && rep.n_pend <= 4) {
'''+'\n'.join('        '+s for s in branch.splitlines())+'''
                }
            }
'''+code[call:]


def build(log):
    if not all(row[5] >= 1 for row in score(log.read_text())):
        raise ValueError('Replay probe failed')
    repo = ROOT/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'], cwd=repo, text=True).strip() != PIN:
        raise ValueError('Requalify upstream first')
    base = ROOT/'dot-experiment/round11/t11'
    subprocess.run(['sha256sum','-c','qualification.txt'], cwd=base, check=True)
    out = HERE/'combined'
    src = repo/'ggml/src/ggml-cuda/gated_delta_net.cu'
    entry, = [c for c in json.loads((repo/'build/compile_commands.json').read_text()) if c['file']==str(src)]
    cmd = shlex.split(entry['command'])
    if not any('sm_87' in f for f in cmd) or cmd[-4:-1] != ['-c',str(src),'-o']:
        raise ValueError('Check SM87 flags')
    link = shlex.split((base/'commands.txt').read_text().splitlines()[1])
    if link[link.index('-o')+1] != str(base/'candidate.so'):
        raise ValueError('Check T11 command')
    link[link.index(str(repo/'build'/cmd[-1]))] = str(out/'replay.o')
    link[link.index('-o')+1] = str(out/'candidate.so')
    code = specialize(src.read_bytes())
    out.mkdir()
    (out/'replay.cu').write_text(code)
    cmd = cmd[:-4]+['-I'+str(src.parent), '-c','replay.cu','-o','replay.o']
    env = dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/'cache'))
    for args in (cmd,link):
        subprocess.run(args,cwd=out,check=True,env=env)
    names = ('replay.cu','replay.o','candidate.so')
    report = ''.join(hashlib.sha256((out/n).read_bytes()).hexdigest()+'  '+n+'\n' for n in names)
    (out/'qualification.txt').write_text(report)
    (out/'libggml-cuda.so.1').symlink_to('candidate.so')
    print(report, end='')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
