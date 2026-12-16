'use strict';

// File handles, names, downloads and comparisons stay in this tab.
window.setupDocuments=function({key,clearIdle,status,canOpen}){
  const el=id=>document.getElementById(id);
  const panel=el('document'), picker=el('document-input'), page=el('doc-page');
  const attach=el('attach'), ask=el('doc-ask'), send=el('doc-send'), save=el('doc-save');
  const tabs=el('doc-tabs'), cancel=el('doc-cancel'), drop=el('document-drop');
  const scope=el('doc-selection');
  let passage=null, candidate=null, mode='original';
  const bytes=text=>new TextEncoder().encode(text).length;
  const limit=48*1024;
  let file=null, original='', revision=null, format='', controller=null, generation=0;
  let bom=false, newline='\n', downloaded=false;

  function note(text,error=false){
    el('doc-status').textContent=text;
    el('doc-status').classList.toggle('error',error);
  }

  // Align words in a bounded table. Large rewrites highlight the changed middle.
  function compare(before,after){
    const tokens=text=>text.match(/[\p{L}\p{M}\p{N}_]+|\s+|./gu)||[];
    const a=tokens(before), b=tokens(after);
    let start=0, m=a.length, n=b.length;
    while(start<m&&start<n&&a[start]===b[start])start++;
    while(m>start&&n>start&&a[m-1]===b[n-1]){m--;n--;}
    page.append(a.slice(0,start).join(''));
    const x=a.slice(start,m), y=b.slice(start,n);
    const add=(tag,text)=>{
      if(!text)return;
      const node=document.createElement(tag);
      node.textContent=text;
      page.append(node);
    };
    const width=y.length+1, cells=(x.length+1)*width;
    if(cells>1000000||!x.length||!y.length){
      add('del',x.join(''));
      add('ins',y.join(''));
    }else{
      const lengths=new Uint16Array(cells);
      for(let i=x.length-1;i>=0;i--)for(let j=y.length-1;j>=0;j--){
        const k=i*width+j;
        lengths[k]=x[i]===y[j]?1+lengths[k+width+1]:Math.max(lengths[k+1],lengths[k+width]);
      }
      let i=0,j=0;
      while(i<x.length||j<y.length){
        const from=i,to=j;
        while(i<x.length&&j<y.length&&x[i]===y[j]){i++;j++;}
        if(i>from){page.append(x.slice(from,i).join(''));continue;}
        while((i<x.length||j<y.length)&&x[i]!==y[j]){
          const k=i*width+j;
          if(j===y.length||(i<x.length&&lengths[k+width]>=lengths[k+1]))i++;
          else j++;
        }
        add('del',x.slice(from,i).join(''));
        add('ins',y.slice(to,j).join(''));
      }
    }
    page.append(a.slice(m).join(''));
  }

  // Offsets come only from the plain current text, never a diff or an older revision.
  document.addEventListener('selectionchange',()=>{
    if(!panel.open||passage||controller||format==='html')return;
    const selection=window.getSelection();
    const node=page.firstChild;
    if(!selection?.rangeCount||!node||node.nodeType!==Node.TEXT_NODE||
       mode!==(revision===null?'original':'edited'))return;
    const range=selection.getRangeAt(0);
    if(range.startContainer!==node||range.endContainer!==node)return;
    const raw=range.toString(), text=raw.trim();
    candidate=null;
    scope.hidden=true;
    if(!text||text===node.data||/[\uD800-\uDBFF]$|^[\uDC00-\uDFFF]/.test(text))return;
    const start=range.startOffset+raw.indexOf(text);
    candidate={start,end:start+text.length};
    scope.hidden=false;
  });

  scope.onclick=()=>{
    if(controller||(!passage&&!candidate))return;
    passage=passage?null:candidate;
    view(revision===null?'original':'edited');
    if(passage)page.querySelector('mark').scrollIntoView({block:'nearest'});
    note(passage?'Only the highlighted text and your request go to the Jetson.':
                 'Send shares the full document and your request with the Jetson.');
    ask.focus();
  };

  function view(next){
    mode=next;
    candidate=null;
    scope.hidden=!passage;
    scope.textContent=passage?'Selection only · Use whole file':'Edit selection';
    for(const button of tabs.children)button.setAttribute('aria-pressed',String(button.dataset.view===mode));
    page.replaceChildren();
    if(mode==='changes')compare(original,revision);
    else if(passage&&(revision===null||mode==='edited')){
      const current=revision??original;
      const mark=document.createElement('mark');
      mark.textContent=current.slice(passage.start,passage.end);
      page.append(current.slice(0,passage.start),mark,current.slice(passage.end));
    }else page.textContent=mode==='original'?original:revision;
    page.scrollTop=0;
    if(mode==='changes')page.querySelector('del,ins')?.scrollIntoView({block:'nearest'});
  }
  for(const button of tabs.children)button.onclick=()=>view(button.dataset.view);

  function buttons(){
    const editing=controller!==null, ready=revision!==null;
    ask.disabled=scope.disabled=editing;
    send.hidden=editing;
    send.textContent=ready?'Revise':'Send';
    send.classList.toggle('primary',!ready);
    cancel.hidden=!editing;
    tabs.hidden=!ready;
    save.hidden=!ready||editing;
    el('doc-form').setAttribute('aria-busy',String(editing));
  }

  function clear(){
    generation++;
    controller?.abort();
    controller=null;
    passage=candidate=null;
    file=revision=null;
    original=ask.value=picker.value='';
    downloaded=false;
    page.replaceChildren();
    el('doc-title').textContent=el('doc-details').textContent='';
    note('');
    panel.close();
    drop.hidden=true;
  }
  function close(){
    if(revision!==null&&!downloaded&&!confirm('Close without saving your edits?'))return;
    clear();
    attach.focus();
  }
  el('doc-close').onclick=close;
  panel.oncancel=e=>{e.preventDefault();close();};
  window.addEventListener('pagehide',clear);

  async function load(files){
    if(!canOpen()||panel.open)return;
    const id=++generation;
    const selected=files[0];
    if(files.length!==1||!selected)return status('Attach one document at a time.',true);
    const ext=selected.name.match(/^.+\.(txt|md|markdown|html?)$/i)?.[1].toLowerCase();
    if(!ext)return status('Choose a UTF-8 text, Markdown or HTML file.',true);
    if(selected.size>limit)return status('Choose a document up to 48 KiB.',true);
    let text,data;
    try{
      data=new Uint8Array(await selected.arrayBuffer());
      text=new TextDecoder('utf-8',{fatal:true}).decode(data);
      if(/[\0-\x08\x0b\x0c\x0e-\x1f]/.test(text))throw Error();
    }catch{
      if(id===generation)status('Could not read this file. Choose a UTF-8 document.',true);
      return;
    }
    if(id!==generation||!canOpen()||document.querySelector('dialog[open]'))return;
    if(!text.trim())return status('This document is empty.',true);
    clearIdle();
    file=selected;
    format=ext.startsWith('htm')?'html':ext==='txt'?'txt':'md';
    bom=data[0]===239&&data[1]===187&&data[2]===191;
    newline=text.includes('\r\n')?'\r\n':'\n';
    original=text.replace(/\r\n/g,'\n');
    el('doc-ext').textContent=format.toUpperCase();
    el('doc-ext').toggleAttribute('data-code',format==='html');
    el('doc-title').textContent=file.name;
    el('doc-details').textContent=file.size.toLocaleString()+' bytes · Original stays on this device';
    ask.value='';
    note(format==='html'?'Send shares this page and your request with the Jetson.':
         'Send shares the full file and your request. Highlight text to edit just that part.');
    view('original');
    buttons();
    panel.showModal();
    ask.focus();
  }

  attach.hidden=false;
  attach.onclick=()=>picker.click();
  picker.onchange=()=>{const files=Array.from(picker.files);picker.value='';load(files);};
  document.addEventListener('dragover',e=>{
    if(!e.dataTransfer.types.includes('Files'))return;
    e.preventDefault();
    drop.hidden=!canOpen()||!!document.querySelector('dialog[open]');
    e.dataTransfer.dropEffect=drop.hidden?'none':'copy';
  });
  document.addEventListener('dragleave',e=>{if(!e.relatedTarget)drop.hidden=true;});
  document.addEventListener('drop',e=>{
    if(!e.dataTransfer.types.includes('Files'))return;
    e.preventDefault();
    drop.hidden=true;
    if(!document.querySelector('dialog[open]'))load(e.dataTransfer.files);
  });

  cancel.onclick=()=>controller?.abort();
  ask.onkeydown=e=>{
    if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){
      e.preventDefault();
      el('doc-form').requestSubmit();
    }
  };
  el('doc-form').onsubmit=async e=>{
    e.preventDefault();
    const instruction=ask.value.trim();
    if(!file||controller||!instruction)return;
    if(bytes(instruction)>4096)return note('Shorten the request to 4 KiB or less.',true);
    if(candidate&&!confirm('Send the whole file? Cancel to choose Edit selection instead.'))return;
    const current=revision??original;
    const text=passage?current.slice(passage.start,passage.end):current;
    const request=controller=new AbortController();
    buttons();
    note('Editing on the Jetson…');
    try{
      const response=await fetch('/api',{method:'POST',signal:request.signal,
        headers:{'X-Session':key,'Content-Type':'application/json'},
        body:JSON.stringify({op:'document',format,text,instruction})});
      if(!response.ok)throw Error();
      const row=await response.json();
      if(controller!==request||request.signal.aborted)throw Error();
      if(row.error){note(row.error,true);return;}
      if(typeof row.document!=='string'||!row.document.trim()||bytes(row.document)>limit)throw Error();
      if(text===row.document){note('No changes. Try a more specific request.');return;}
      const next=passage?current.slice(0,passage.start)+row.document+current.slice(passage.end):row.document;
      if(bytes(next)>limit)return note('The edited file exceeds 48 KiB. Try a shorter edit.',true);
      if(passage)passage.end=passage.start+row.document.length;
      revision=next;
      downloaded=false;
      ask.value='';
      buttons();
      view('changes');
      note(revision===original?'Back to the original text.':'Review the changes, then save a copy or ask for another edit.');
    }catch{
      if(controller===request)note(request.signal.aborted?'Edit cancelled.':'No complete edit received. Try again.',true);
    }finally{
      if(controller===request){controller=null;buttons();ask.focus();}
    }
  };

  save.onclick=()=>{
    if(!file||controller||revision===null)return;
    const name=file.name.replace(/(\.[^.]+)$/,' - edited$1');
    const data=(bom?'\uFEFF':'')+revision.replace(/\r?\n/g,newline);
    const url=URL.createObjectURL(new Blob([data],{type:'application/octet-stream'}));
    const link=document.createElement('a');
    link.download=name;
    link.href=url;
    link.click();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
    downloaded=true;
    note('Download requested for “'+name+'”. Check your browser downloads.');
  };
  return clear;
};
