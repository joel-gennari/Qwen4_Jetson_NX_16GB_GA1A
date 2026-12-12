"""T4 combines T3 down projections with the qualified arithmetic IQ2_XXS fused dot."""
from pathlib import Path
import os
import re
import subprocess
import sys
from probe_up import candidate, iq, root

def generate(work):
    iq.generate(work, all_down=True)
    with (work/"packed.cuh").open("a") as out:
        out.write("\n"+candidate("expand").replace("packed_iq2_xxs","expand_iq2_xxs")+"\n")
    src = work/"mmvq.cu"
    text = src.read_text()
    a = text.index("static __global__ void mul_mat_vec_q_moe(")
    b = text.index("\n}",a)
    src.write_text(text[:a]+iq.replace_once(text[a:b],
        "constexpr vec_dot_q_cuda_t vec_dot_q_cuda = get_vec_dot_q_cuda(type);",
        "constexpr vec_dot_q_cuda_t vec_dot_q_cuda = type == GGML_TYPE_IQ2_XXS && has_fusion ? expand_iq2_xxs : get_vec_dot_q_cuda(type);")+text[b:])

if __name__=="__main__":
    mode,name=sys.argv[1:]
    assert re.fullmatch("[a-z0-9_-]+",name)
    work=root/name
    if work.is_symlink(): raise ValueError("linked directory")
    os.environ.update(TMPDIR=str(work),CUDA_CACHE_PATH=str(work/"cache"))
    iq.driver.ROOT = root
    iq.driver.generate = generate
    if mode=="build":
        work.mkdir()
        iq.driver.build(work)
    elif mode=="verify":
        if (work/"libggml-cuda.so.1").is_symlink(): raise ValueError("already qualified")
        # Compile a fresh standalone test against the actual header for the added function.
        import shlex
        src=(root/"parity.cu").read_text()
        src=src.replace('#include "packed.cuh"', '#include "packed.cuh"\n#undef IQ2_HALF_WARP\n#undef IQ2_ALL_DOWN\n#define packed_iq2_xxs expand_iq2_xxs')
        src=src.replace('    test<GGML_TYPE_IQ2_XS, block_iq2_xs>("IQ2_XS", rng, device_ids);','')
        (work/"fused.cu").write_text(src)
        args=shlex.split((work/"commands.txt").read_text().splitlines()[-1])
        args[-3:]=["fused.cu","-o","fused"]
        subprocess.run(args,cwd=work,check=True)
        result=subprocess.check_output([str(work/"fused")],cwd=work,text=True)
        print(result,flush=True)
        (work/"fused.txt").write_text(result)
        iq.driver.verify(work)
    else: raise ValueError(mode)
