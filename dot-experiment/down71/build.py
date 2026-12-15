"""Build against deployed kernels and the original SM87 probe flags."""
import os
from pathlib import Path
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from verify12.build import PIN, checked
from score import MODES

BASE = HERE.parent/'group15/full'
T7 = HERE.parent/'round7/bench'
PACKED = '5040bac6b16407b4b2647d80552bc70a94889f5eace66a97ff090635245e3e38'


def fixture():
    p = checked(HERE.parent/'down14/probe.inc','3025b7b59975580bc808b6e9b66a07afe24f2b4e413ffcce6df3ef12d280ee40')
    p = p.replace('modes=4;',f'modes={len(MODES)+1};')
    start = p.index('    auto launch')
    end = p.index('    cudaEvent_t',start)
    body = (HERE/'capture.inc').read_text()
    lines = []
    for m, (w,stage,local,tiles) in enumerate(MODES,1):
        lines.append(f'        if (mode=={m}) down71<type,{w},{stage},{local},{tiles}>'
                     f'<<<dim3(rows/{2*w*tiles},40),dim3(32,{w}),0,stream>>>(x,y,plan,b,steps,sy,rows*routes,rows*steps,cols/32,rows);')
    p = p[:start]+body.replace('// MODES','\n'.join(lines))+p[end:]
    p = p.replace('        int matched = 0;', '''        cudaGraphExec_t exec[modes];
        for (int m=0;m<modes;++m) {
            cudaGraph_t graph;
            CHECK(cudaStreamBeginCapture(stream,cudaStreamCaptureModeGlobal));
            launch(m,stride,sy);
            CHECK(cudaStreamEndCapture(stream,&graph));
            CHECK(cudaGraphInstantiate(&exec[m],graph,nullptr,nullptr,0));
            CHECK(cudaGraphDestroy(graph));
        }
        int matched = 0;''')
    p = p.replace('            launch(m,stride,sy);\n            CHECK(cudaGetLastError());',
                  '''            CHECK(cudaDeviceSynchronize());
            CHECK(cudaGraphLaunch(exec[m],stream));
            CHECK(cudaStreamSynchronize(stream));''')
    p = p.replace('        if (unique < 24) continue;', '        if (unique >= 24)')
    p = p.replace('r=-modes; r<20;', 'r=-modes; r<24;')
    p = p.replace('(j+r+modes)%modes','((pass ? modes-j : j)+r+modes)%modes')
    p = p.replace('cudaEventRecord(first)','cudaEventRecord(first,stream)').replace('cudaEventRecord(last)','cudaEventRecord(last,stream)')
    p = p.replace('k<8;++k) launch(m,stride,sy);','k<8;++k) CHECK(cudaGraphLaunch(exec[m],stream));')
    p = p[:p.index('            if (r>=0)')] + '''            if (r>=0) {
                printf("timing %s %d %d %d",name,pass,unique,r);
                for (int v : ns) printf(" %d",v);
                puts("");
            }
        }
        for (auto g : exec) CHECK(cudaGraphExecDestroy(g));
    }
    CHECK(cudaStreamDestroy(stream));
''' + p[p.index('    CHECK(cudaEventDestroy'):]
    p=p.replace('141719 : 141113','71097 : 71023').replace('        trial<GGML_TYPE_IQ2_S,',
        '        trial<GGML_TYPE_IQ2_XXS,block_iq2_xxs>("xxs",pass,rng);\n        trial<GGML_TYPE_IQ2_S,')
    return p


def prefix():
    orig = checked(T7/'probe.cu','5d9858e6ce1e67c62aecb7cb6273bc0b439ad32eaacad0a8594d665e8287317b')
    return orig[:orig.index('template<ggml_type type, class X, bool up>')].replace('tokens = 4','tokens = 5').replace('#include "up.cuh"','#include "tile.cuh"')


def build():
    repo = HERE.parents[1]/'llama.cpp'
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()!=PIN:
        raise ValueError('Requalify upstream')
    args=shlex.split(checked(T7/'command','2047d541ce496fe43263038d791cdfdf90374cc5d6638905df1600cb9ebeaa19'))
    if args[-3:]!=['probe.cu','-o','probe'] or not any('sm_87' in f for f in args):
        raise ValueError('Unexpected SM87 probe command')
    out=HERE/'bench'
    out.mkdir()
    (out/'fast.cuh').write_text(checked(BASE/'packed.cuh',PACKED))
    (out/'tile.cuh').write_bytes((HERE/'tile.cuh').read_bytes())
    (out/'probe.cu').write_text(prefix()+fixture())
    env=dict(os.environ,TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
    subprocess.run(args[:-3]+['-Xptxas=-v']+args[-3:],cwd=out,env=env,check=True)
    print('Ready')


if __name__=='__main__':
    build()
