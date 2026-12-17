"""Assemble an isolated no-model replay from the pinned Round 71 fixture."""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'down71'
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(OLD))
from down71 import build as prior
from verify12.build import checked, once
from jetson.ista96.bundle import BIN, RUNTIME, ROOT, manifest

# Warps per CTA, stage activations, stage codebook, row pairs per warp.
MODES = ((4,1,0,2), (4,1,0,4), (4,1,0,8), (8,1,0,4), (8,1,0,8),
         (4,1,1,4), (4,1,1,8), (8,1,1,4), (8,1,1,8), (4,0,0,4), (8,0,0,4))


def fixture():
    checked(OLD/'build.py', '4dacfd48a88331457f779af1766872eac9bd0627ac477e22a3b3b81efc129cab')
    checked(OLD/'capture.inc', 'e93f9c42a8cb7f8bfe198ad9b2ca135caa34eb223101e5d9f32127f718aef9b2')
    prior.MODES = MODES
    f = prior.fixture()
    start = f.index('            if constexpr (type==GGML_TYPE_IQ2_XS)')
    end = f.index('            return;', start)
    f = f[:start] + '''            mul_mat_vec_q_moe<type,2,false><<<dim3(rows/2,routes),dim3(32,tokens),0,stream>>>(
                x,y,ids,ggml_cuda_mm_fusion_args_device{},a,cols,make_uint3(1,3,8),rows,
                steps,sy,rows*routes,rows*steps,cols/32,rows,tokens,stride);
''' + f[end:]
    f = f[:f.index('        trial<')] + '''        trial<GGML_TYPE_IQ3_S,block_iq3_s>("iq3s",pass,rng);
    }
    puts("complete");
}
'''
    return once(f, '71097 : 71023', '98041 : 98017').replace('down71<', 'down98<')


def tile():
    x = checked(OLD/'tile.cuh', 'bc2e3859d4eeed2a5954d457b17312dd0927d928d571d86eeaf27bb62132ab54')
    x = (HERE/'iq3.cuh').read_text() + '\n' + x[x.index('// One CTA'):]
    x = x[:x.index('    constexpr bool xxs')] + '    constexpr int entries=local ? 512 : 0;\n' + x[x.index('    __shared__'):]
    x = x[:x.index('        if constexpr (xxs)')] + '        table[i]=iq3s_grid[i];\n' + x[x.index('    }\n    __syncthreads();'):]
    return x.replace('down71(', 'down98(').replace('decode71<', 'decode98<')


def bundle(out):
    out.mkdir(mode=0o700)
    (out/'fixture.inc').write_text(fixture())
    (out/'tile.cuh').write_text(tile())
    shutil.copyfile(HERE/'build.py', out/'build.py')
    (out/'runtime.sha256').write_text(manifest(ROOT/'jetson', RUNTIME)+BIN)
    run = (ROOT/'jetson/ista96/run').read_text()
    run = (run[:run.index('stage=$2')] + run[run.index('(cd "$d"'):run.index('cmp "$d/weights')]
           + run[run.index('cmp profile profile.boost72'):run.index('# Bind the expensive')]
           + run[run.index('exec 9>runs/lock'):run.index('arm()')])
    mapped = 'grep -Fq "$PWD/router/r88/" "/proc/$(cat logs/server.pid)/maps"'
    run = once(run, 'exec 9>runs/lock', mapped+'\nexec 9>runs/lock')
    run = once(run, '    echo "$rc" >', '    '+mapped+'\n    idle\n    echo "$rc" >')
    (out/'run').write_text(run + '''python3 -B tune/monitor.py "$out/build.csv" python3 -B "$d/build.py" > "$out/build.log" 2>&1
python3 -B tune/monitor.py "$out/probe.csv" "$d/bench/probe" > "$out/probe.txt" 2> "$out/probe.log"
test ! -s "$out/probe.log"
''')
    (out/'inputs.sha256').write_text(manifest(out, [p.name for p in out.iterdir()]))


if __name__ == '__main__':
    bundle(Path(sys.argv[1]))
