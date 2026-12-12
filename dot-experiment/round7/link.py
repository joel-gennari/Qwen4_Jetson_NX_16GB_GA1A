"""Specialize the qualified T7 paths in a fresh private build."""
from driver import *
from report import winners

assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==pin
assert sha(t6/'candidate.so')=='c26e4eb2358a70b77dbf79cff1ec64cf1c333ba32c3d8771e20adda76002a33c'
assert sha(t6/'mmvq.cu')=='96e305fd1bed66fbbc96e0d7cb47544166c3a111534dde8bd4f5f05dca1b4b27'
assert sha(t6/'packed.cuh')=='49aaa6cff3f596f51a9d755ca43a1e5d9b9bb2c1cfef87fb2399f3ed2cb57aa3'
assert sha(root.parent/'next/t5/mmq-few.o')=='f9177f5a97df9ac567d02e48d4b30e3f3cea7a0299d305855516d7d765330aab'
assert int(re.search(r'MemAvailable:\s+(\d+)',Path('/proc/meminfo').read_text())[1])>3200*1024
assert winners((root/'run.log').read_text())==[2,0,1,1]
packed=generate()
assert packed==(bench/'fast.cuh').read_text()
src=(t6/'mmvq.cu').read_text()
src=replace(src,'int c_rows_per_block, bool has_fusion = false>\n__launch_bounds__(get_mmvq_mmid_max_batch_for_device','int c_rows_per_block, bool has_fusion = false, bool special = false>\n__launch_bounds__(get_mmvq_mmid_max_batch_for_device')
src=replace(src,'has_fusion ? expand_iq2_xxs :','has_fusion ? (special ? select_iq2_xxs<true> : expand_iq2_xxs) :')
down='''            ggml_cuda_kernel_launch(t6_down<type>, launch_params, vx, vy, ids, dst,
                stride_row_x, stride_col_y, stride_col_dst, stride_channel_x,
                stride_channel_y, stride_channel_dst, ids_stride);'''
src=replace(src,down,'''            if constexpr (type != GGML_TYPE_IQ2_XXS) {
                if (ncols_dst >= 2 && ncols_dst <= 4) {
                    ggml_cuda_kernel_launch((t7_down<type, false>), launch_params, vx, vy, ids, dst,
                        stride_row_x, stride_col_y, stride_col_dst, stride_channel_x,
                        stride_channel_y, stride_channel_dst, ids_stride);
                    return;
                }
            }
'''+down)
start=src.index('    if (has_fusion) {\n        ggml_cuda_kernel_launch(mul_mat_vec_q_moe')
call=src[src.index('        ggml_cuda_kernel_launch',start):src.index('    } else {',start)]
src=src[:start]+'''    if constexpr (type == GGML_TYPE_IQ2_XXS) {
        if (fusion.gate && !fusion.shared_up && !fusion.x_bias && !fusion.gate_bias &&
            fusion.glu_op == GGML_GLU_OP_SWIGLU && warp_size == 32 && ncols_x == 2048 &&
            nrows_x == 512 && nchannels_dst == 8 && nchannels_y.z == 1 && ncols_dst >= 2 && ncols_dst <= 4) {
'''+call.replace('rows_per_block, true>','rows_per_block, true, true>')+'''            return;
        }
    }
'''+src[start:]
out=root/'t7'
out.mkdir()
os.environ.update(TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
(out/'packed.cuh').write_text(packed)
(out/'mmvq.cu').write_text(src)
args,ld=map(shlex.split,(t6/'commands.txt').read_text().splitlines())
args[args.index('-I'+str(t6))]='-I'+str(out)
ld[ld.index(str(t6/'mmvq.o'))]=str(out/'mmvq.o')
ld[ld.index('-o')+1]=str(out/'candidate.so')
(out/'commands.txt').write_text(shlex.join(args)+'\n'+shlex.join(ld)+'\n')
for cmd in [args,ld]:
    print('Building',cmd[cmd.index('-o')+1],flush=True)
    subprocess.run(cmd,cwd=out,check=True)
report=''.join(sha(f)+'  '+f.name+'\n' for f in [out/'packed.cuh',out/'mmvq.cu',out/'candidate.so'])
(out/'qualification.txt').write_text(report)
print(report,flush=True)
(out/'libggml-cuda.so.1').symlink_to('candidate.so')
