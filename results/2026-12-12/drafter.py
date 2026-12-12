import json,subprocess,os,hashlib,time
r=json.load(open('registry.json'))
for f in r['siblings']:
 name=f['rfilename']
 if not name.startswith(('MTP/dflash-Qwen4-35B-A3B-Q4_K_M.gguf', 'MTP/DFLASH_')): continue
 url='https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/'+r['sha']+'/'+name
 out='models/'+name.split('/')[-1]
 if os.path.exists(out):continue
 print(time.ctime(),name)
 subprocess.run(['curl','-fsSL','--retry','4','-o',out+'.part',url],check=True)
 if f.get('lfs'):
  h=f['lfs']['sha256']
  subprocess.run(['sha256sum','-c','-'],input=f'{h}  {out}.part\n',text=True,check=True)
  with open('models/draft.sha256','a') as fp:print(h,'',out,file=fp)
 os.rename(out+'.part',out)
 print(time.ctime(),out)
