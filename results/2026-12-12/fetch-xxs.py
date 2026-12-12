import json,subprocess,pathlib,os,time
r=json.load(open('registry.json'))
for q in ('UD-IQ2_XXS',):
 for f in sorted(r['siblings'],key=lambda x:x['rfilename']):
  name=f['rfilename']
  if not name.startswith(q+'/') or '00002-of' in name: continue
  h=f['lfs']['sha256']
  out=pathlib.Path('models')/name.split('/')[-1]
  if '00002-of' in name:
   out=out.parent/'ple-IQ4_NL.gguf'
  if out.exists(): continue
  print(time.ctime(),'fetch',name,flush=True)
  part=str(out)+'.ahead'
  url='https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/'+r['sha']+'/'+name
  subprocess.run(['curl','-fLsS','--retry','6','--retry-delay','3','--speed-limit','10000','--speed-time','60','-C','-','-o',part,url],check=True)
  assert os.stat(part).st_size==f['lfs']['size']
  subprocess.run(['sha256sum','-c','-'],input=f'{h}  {part}\n',text=True,check=True)
  os.rename(part,out)
  with open('models/SHA256SUMS','a') as fp:print(h,'',out,file=fp)
  print(time.ctime(),'verified',out,flush=True)
