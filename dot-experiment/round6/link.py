from driver import *
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()==pin
assert int(re.search(r'MemAvailable:\s+(\d+)',Path('/proc/meminfo').read_text())[1])>2100*1024
assert sha(t5/'mmq-few.o')=='f9177f5a97df9ac567d02e48d4b30e3f3cea7a0299d305855516d7d765330aab'
assert sha(bench/'fast.cuh')==(bench/'header.sha256').read_text().strip()
assert generate(types)==(bench/'fast.cuh').read_text()
log=(root/'run.log').read_text()
assert log.count('0/573440')==3 and log.count('0/65536')==3 and log.count('0/524288')==2
pairs=re.findall(r'T5 ([0-9.]+), T6 ([0-9.]+),',log)
assert len(pairs)==3
selected=[t for t,(a,b) in zip(types,pairs) if float(b)<float(a)*.99]
print('Arithmetic',selected,flush=True)
assert selected
out=root/'t6'
out.mkdir()
os.environ.update(TMPDIR=str(out),CUDA_CACHE_PATH=str(out/'cache'))
(out/'packed.cuh').write_text(generate(selected))
(out/'mmvq.cu').write_text(once((t4/'mmvq.cu').read_text(),'ggml_cuda_kernel_launch(iq2_down<type>','ggml_cuda_kernel_launch(t6_down<type>'))
args=shlex.split((t4/'commands.txt').read_text().splitlines()[0])
args[args.index('-I'+str(t4))]='-I'+str(out)
ld=shlex.split((t5/'commands.txt').read_text().splitlines()[1])
assert ld.count(str(t4/'mmvq.o'))==1 and str(t5/'mmq-few.o') in ld
ld[ld.index(str(t4/'mmvq.o'))]=str(out/'mmvq.o')
ld[ld.index('-o')+1]=str(out/'candidate.so')
(out/'commands.txt').write_text(shlex.join(args)+'\n'+shlex.join(ld)+'\n')
for cmd in [args,ld]:
    print('Building',cmd[cmd.index('-o')+1],flush=True)
    subprocess.run(cmd,cwd=out,check=True)
report=''.join(sha(f)+'  '+f.name+'\n' for f in [bench/'fast.cuh',out/'packed.cuh',out/'mmvq.cu',t5/'mmq-few.o',out/'candidate.so'])
(out/'qualification.txt').write_text(report)
print(report)
(out/'libggml-cuda.so.1').symlink_to('candidate.so')
