'use strict';
// Keep handles and the unselected directory listing in this tab only.
function setupFolders({inspect,changed,closePreview}){
  const id=name=>document.getElementById(name);
  const panel=id('folder-panel'), notice=id('folder-notice'), filter=id('folder-search');
  const dialog=id('new-project'), picker=id('folder-input'), badge=id('folder-attached');
  const narrow=matchMedia('(max-width: 1080px)');
  const native=typeof window.showDirectoryPicker==='function';
  const guide=path=>path.toLowerCase()==='agents.md';
  const skip=name=>name.startsWith('.')||/^(node_modules|dist|build|vendor|__pycache__|target|coverage|venv)$/i.test(name);
  const allowed=name=>!skip(name)&&!/credentials?|secrets?|password|private[_-]?key/i.test(name)&&
    /\.(md|mdx|txt|text|rst|tex|csv|tsv|json|ya?ml|toml|html?|css|scss|xml|js|mjs|cjs|jsx|ts|tsx|vue|svelte|py|rb|java|go|rs|swift|kt|cs|cpp|cc|c|h|hpp|php|sh|sql|lua|dart|glsl)$/i.test(name);
  let root=null, entries=[], selected=new Set(), loading=false;

  function show(open){
    panel.hidden=!open;
    id('folder-toggle').setAttribute('aria-expanded',String(open));
  }
  show(!narrow.matches);
  narrow.onchange=()=>show(!narrow.matches);
  id('folder-toggle').onclick=()=>{
    const open=panel.hidden||!id('html-preview').hidden;
    closePreview();
    show(open);
  };
  id('folder-hide').onclick=()=>{show(false);id('folder-toggle').focus();};
  badge.onclick=()=>{closePreview();show(true);};
  document.addEventListener('keydown',event=>{
    if(event.key==='Escape'&&!panel.hidden&&narrow.matches&&!document.querySelector('dialog[open]'))show(false);
  });
  id('folder-new').hidden=!native;
  function summary(){
    const count=selected.size;
    badge.hidden=!count;
    badge.textContent=Array.from(selected).join(' · ');
    badge.title='Selected files · '+badge.textContent;
    id('folder-count').textContent=count+' selected · '+entries.length+' text files';
    changed();
  }
  function renderList(){
    const query=filter.value.toLowerCase();
    const rows=entries.filter(item=>item.path.toLowerCase().includes(query));
    const list=id('folder-list');
    list.replaceChildren();
    for(const item of rows.slice(0,300)){
      const label=document.createElement('label'), box=document.createElement('input');
      box.type='checkbox';
      box.checked=selected.has(item.path);
      box.onchange=()=>{
        if(box.checked)selected.add(item.path);
        else selected.delete(item.path);
        summary();
      };
      const button=document.createElement('button');
      button.type='button';
      button.title='View '+item.path;
      button.onclick=()=>perform(async()=>inspect(item.path,await read(item)));
      label.append(box,document.createTextNode(item.path));
      label.classList.toggle('guidance',guide(item.path));
      const row=document.createElement('div');
      button.textContent='View';
      button.setAttribute('aria-label','View '+item.path);
      row.append(label,button);
      list.append(row);
    }
    if(!rows.length)list.textContent='No matching text files.';
    if(rows.length>300)list.append('Showing 300 matches. Filter to narrow the list.');
  }
  filter.oninput=renderList;
  async function perform(action){
    if(loading)return;
    loading=true;
    id('folder-controls').disabled=true;
    notice.textContent='';
    try{await action();}
    catch(error){
      if(error.name!=='AbortError')notice.textContent=error.message;
    }finally{
      loading=false;
      id('folder-controls').disabled=false;
    }
  }
  async function collect(directory,items,prefix=''){
    for await(const entry of directory.values()){
      if(skip(entry.name))continue;
      const path=prefix+entry.name;
      if(entry.kind==='directory')await collect(entry,items,path+'/');
      else if(allowed(entry.name))items.push({path,handle:entry});
    }
  }
  function display(directory,items,name,refresh=false){
    root=directory;
    entries=items.sort((a,b)=>Number(guide(b.path))-Number(guide(a.path))||a.path.localeCompare(b.path));
    const primary=entries.find(item=>guide(item.path));
    const previous=selected;
    selected=new Set(entries.filter(item=>refresh?previous.has(item.path):item===primary).map(item=>item.path));
    id('folder-name').textContent=name;
    id('folder-content').hidden=false;
    id('folder-intro').hidden=true;
    id('folder-guide').hidden=!root||!!primary;
    id('folder-refresh').hidden=!root;
    filter.value='';
    notice.textContent='';
    summary();
    renderList();
  }
  async function open(directory,refresh=false){
    notice.textContent='Reading file names…';
    const items=[];
    await collect(directory,items);
    display(directory,items,directory.name,refresh);
  }
  id('folder-open').onclick=()=>{
    if(native)return perform(async()=>open(await window.showDirectoryPicker({mode:'read'})));
    picker.click();
  };
  picker.onchange=()=>{
    const items=[];
    let name='';
    for(const file of picker.files){
      const [folder,...parts]=file.webkitRelativePath.split('/');
      name=folder;
      if(parts.some(skip)||!allowed(file.name))continue;
      items.push({path:parts.join('/'),handle:{getFile:async()=>file}});
    }
    if(name)display(null,items,name);
    picker.value='';
  };
  id('folder-refresh').onclick=()=>perform(()=>open(root,true));
  id('folder-remove').onclick=()=>{
    root=null;
    entries=[];
    selected.clear();
    id('folder-content').hidden=true;
    id('folder-intro').hidden=false;
    id('folder-name').textContent=filter.value='';
    id('folder-list').replaceChildren();
    notice.textContent='Folder disconnected. Earlier messages remain in this chat.';
    summary();
  };
  async function createGuide(directory,text){
    for await(const name of directory.keys()){
      if(guide(name))throw Error('AGENTS.md already exists. Refresh the folder.');
    }
    const handle=await directory.getFileHandle('AGENTS.md',{create:true});
    if((await handle.getFile()).size)throw Error('AGENTS.md already contains text. Refresh the folder.');
    const stream=await handle.createWritable();
    await stream.write(text.trim()+'\n');
    await stream.close();
  }
  id('folder-guide').onclick=()=>perform(async()=>{
    if(await root.requestPermission({mode:'readwrite'})!=='granted')throw Error('Write access is required to create AGENTS.md.');
    await createGuide(root,id('project-guide').defaultValue);
    selected.add('AGENTS.md');
    await open(root,true);
  });
  id('folder-new').onclick=()=>{
    id('create-project').reset();
    id('new-project-error').textContent='';
    dialog.showModal();
  };
  id('cancel-project').onclick=()=>dialog.close();
  id('create-project').onsubmit=async event=>{
    event.preventDefault();
    const name=id('project-name').value.trim(),text=id('project-guide').value.trim();
    const error=id('new-project-error');
    if(!name||name.startsWith('.')||/[\\/]/.test(name)||!text){
      error.textContent='Enter a folder name without slashes and include project guidance.';
      return;
    }
    const submit=id('create-project').querySelector('button[type=submit]');
    submit.disabled=true;
    try{
      const parent=await window.showDirectoryPicker({mode:'readwrite'});
      for await(const entry of parent.keys()){
        if(entry.toLowerCase()===name.toLowerCase())throw Error('That name is taken. Choose a new folder name.');
      }
      const created=await parent.getDirectoryHandle(name,{create:true});
      await createGuide(created,text);
      dialog.close();
      await perform(()=>open(created));
    }catch(e){
      if(e.name!=='AbortError')error.textContent=e.message;
    }finally{submit.disabled=false;}
  };
  async function read(item,budget=49152){
    try{
      const file=await item.handle.getFile();
      if(file.size>budget)throw new RangeError('Select up to 48 KiB of text in total.');
      const text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
      if(text.includes('\0'))throw Error();
      return text;
    }catch(error){
      if(error instanceof RangeError)throw error;
      throw Error('Cannot read '+item.path+'. Check that it is UTF-8 text and reopen the folder.');
    }
  }
  return async()=>{
    if(loading)throw Error('Wait for the folder to finish loading.');
    if(selected.size>32)throw Error('Choose up to 32 files.');
    const files=[];
    let remaining=49152;
    for(const item of entries){
      if(!selected.has(item.path))continue;
      const text=await read(item,remaining);
      remaining-=new TextEncoder().encode(text).length;
      files.push({path:item.path,text});
    }
    return files;
  };
}
