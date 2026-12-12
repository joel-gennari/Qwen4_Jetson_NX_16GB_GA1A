'use strict';
const byId = id => document.getElementById(id);
const key = location.hash.slice(1) || sessionStorage.getItem('key');
if(key)sessionStorage.setItem('key',key);
history.replaceState(null,'','/');
const ask=byId('ask'), thread=byId('thread');
const controls=document.querySelectorAll('button:not(#power):not(#power-panel button),select,textarea,input');
const element=(tag,text,cls)=>{
  const node=document.createElement(tag);
  if(cls)node.className=cls;
  node.textContent=text;
  return node;
};
function status(text,error=false) {
  byId('status').textContent=text;
  byId('status').classList.toggle('error',error);
}
function inspect(title,text) {
  byId('title').textContent=title;
  byId('source').textContent=text;
  byId('inspect').showModal();
}
function sources(ctx,preview,question) {
  byId('files').replaceChildren();
  byId('count').textContent=ctx.files.length || '';
  const summary=ctx.indexed ? ctx.indexed.toLocaleString()+' files indexed · '+ctx.seconds+' s' : 'No new project search';
  const extra=ctx.related?' · '+ctx.related+' via related words':ctx.semantic==='fallback'?' · Keyword search':'';
  byId('stats').textContent=summary+extra+' · '+(ctx.bytes/1024).toFixed(1)+' KB in this turn';
  for(const f of ctx.files){
    const b=element('button',f.path+' · '+(f.whole?'full':f.first_line+'–'+f.last_line)+(f.reused?' · in chat':''));
    b.type='button';
    b.onclick=()=>inspect(f.path,f.text);
    byId('files').append(b);
  }
  if(preview) {
    const additions=ctx.files.filter(f=>!f.reused).map(f=>f.text).join('\n');
    const effort='Thinking · '+ctx.effort+(ctx.budget?' (up to '+ctx.budget.toLocaleString()+' tokens)':'')+'\n\n';
    const prior=byId('messages').childElementCount?'Earlier turns and their sources will also be sent.\n\n':'';
    inspect('Context preview',effort+prior+[additions,ctx.notes,question].filter(Boolean).join('\n\n'));
  }
}
let reviewing=null;
function proposals(rows) {
  byId('proposals').hidden=!rows.length;
  byId('suggestions').replaceChildren();
  for(const text of rows) {
    const row=element('div',text,'proposal');
    const review=element('button','Review');
    const dismiss=element('button','Dismiss');
    review.type=dismiss.type='button';
    review.onclick=()=>{
      if(busy)return;
      const note=byId('note');
      if(note.value && note.value!==text && !confirm('Replace the unsaved note draft?'))return;
      reviewing=text;
      note.value=text;
      note.focus();
      status('Edit if needed, then select Save note.');
    };
    dismiss.onclick=()=>run({op:'dismiss',text});
    const actions=element('div','','actions');
    actions.append(review,dismiss);
    row.append(actions);
    byId('suggestions').append(row);
  }
}
function notes(rows) {
  byId('notes').replaceChildren();
  for(const row of rows) {
    const div=element('div',row.text,'note');
    if(row.kind)div.prepend(element('strong',row.kind==='fix'?'Verified fix'+(row.scope?' · '+row.scope:''):'Decision','note-type'));
    const b=element('button','Forget');
    b.type='button';
    b.onclick=()=>{ if(confirm('Forget this note and clear the open conversation?')) run({op:'forget',id:row.id}); };
    div.append(b);byId('notes').append(div);
  }
}
function render(node,answer){
  const chunks=answer.split('```');
  node.replaceChildren(...chunks.map((part,i)=>i%2 ?
    element('pre',part.replace(/^[a-z0-9_+.#-]*\n/i,'')) : document.createTextNode(part)));
}
let busy=false, previewDigest=null;
async function run({draft,repair:repairing,...data}) {
  if(busy)return;
  busy=true;
  for(const item of controls)item.disabled=true;
  let article,body,answer='',completed=false,effort='off';
  status(data.op==='send'||data.op==='preview'?'Preparing context…':'Connecting…');
  try {
    const response=await fetch('/api',{method:'POST',headers:{'X-Session':key,'Content-Type':'application/json'},body:JSON.stringify(data)});
    if(response.status===403){
      sessionStorage.removeItem('key');
      throw Error('Open the full private link from the launcher.');
    }
    if(!response.ok)throw Error('Chat unavailable. Check the connection.');
    const reader=response.body.getReader();
    const decoder=new TextDecoder();
    let buffer='';
    while(true) {
      const {done,value}=await reader.read();
      if(done)break;
      buffer+=decoder.decode(value,{stream:true});
      const lines=buffer.split('\n');
      buffer=lines.pop();
      for(const line of lines) {
        const row=JSON.parse(line);
        if(row.error)throw Error(row.error);
        if(row.proposals)proposals(row.proposals);
        if(row.name) {
          if(data.op==='state'){
            byId('power').hidden=!row.power_status;
            if(row.project){
              document.body.classList.remove('plain');
              byId('label').textContent='PROJECT CHAT';
              byId('guide').textContent='Describe a bug or name a symbol. Preview shows the code and notes selected on the project host.';
              byId('privacy').textContent='Check for sensitive details before sending to the model. Source files stay read-only.';
            }else{
              byId('mode').value='off';
              byId('privacy').textContent='No repository or saved notes are connected. New chat clears this shared conversation.';
            }
          }
          if(row.auto_trial && !byId('think').querySelector('option[value="auto"]')){
            byId('think').add(new Option('Auto · Trial','auto'));
          }
          if(row.low_trial && !byId('think').querySelector('option[value="low"]')){
            byId('think').add(new Option('Low · Trial','low'));
          }
          byId('project').textContent=row.name;
          document.title=row.name+' · Qwen4';
          notes(row.notes);
          if(data.op==='state' && row.turns) {
            byId('intro').hidden=true;
            for(const [q,a] of row.transcript) {
              const reply=element('article','');
              const text=element('div','','answer');
              render(text,a);
              reply.append(element('div','QWEN4','label'),text);
              byId('messages').append(element('article',q,'user'),reply);
            }
            thread.scrollTop=thread.scrollHeight;
          }
          if(data.op==='reset'||data.op==='forget') {
            previewDigest=null;
            outcomes.value='';
            repair.value='chat';
            updateMode();
            byId('messages').replaceChildren();byId('intro').hidden=false;
            byId('files').replaceChildren();byId('count').textContent='';
            byId('stats').textContent='Selected automatically for each question.';
          }
          if(data.op==='save' || data.op==='reset' || data.op==='forget' ||
             (data.op==='dismiss' && reviewing===data.text)) {
            if(data.op==='save'||byId('note').value===reviewing)byId('note').value='';
            byId('kind').value='note';
            byId('scope').value='';
            byId('scope-box').hidden=true;
            reviewing=null;
          }
          status(row.turns&&data.op==='state'?'Existing context active · '+row.turns+' prior turns':data.op==='save'?'Note saved on the project host':'');
        }
        if(row.context) {
          if(data.op==='preview')previewDigest=row.context.digest;
          effort=row.context.effort;
          sources(row.context,data.op==='preview',data.question);
          status(data.op==='preview'?'Preview only · Model not called':'Checking context on the Jetson…');
        }
        if(row.tokens) {
          previewDigest=null;
          status('Reading about '+row.tokens.toLocaleString()+' of '+row.capacity.toLocaleString()+' tokens…');
          byId('intro').hidden=true;
          article=element('article','');
          body=element('div','','answer');
          article.append(element('div','QWEN4','label'),body);
          byId('messages').append(element('article',data.question,'user'),article);
          ask.value='';
          thread.scrollTop=thread.scrollHeight;
        }
        if(row.thinking)status('Thinking on the Jetson…');
        if(row.delta) {
          const stick=thread.scrollHeight-thread.clientHeight-thread.scrollTop<100;
          answer+=row.delta;
          render(body,answer);status('Generating…');
          if(stick)thread.scrollTop=thread.scrollHeight;
        }
        if(row.done){
          completed=true;
          if(repairing){
            outcomes.value='';
            repair.value='chat';
            updateMode();
          }
          const speed=row.rate?row.rate.toFixed(1)+' tokens/s · ':'';
          const selection=data.think==='auto'?'Auto → '+effort+' · ':
            data.think==='failure'?'On failure → '+effort+' · ':'';
          const label=selection+(row.thought?'Thinking used · ':effort!=='off'?'Thinking unconfirmed · ':'');
          status(label+speed+row.elapsed+' s · '+(row.cached||0).toLocaleString()+' tokens reused'+(row.done==='length'?' · Output limit reached':''));
        }
      }
    }
    if(data.op==='send'&&!completed)throw Error('Reply interrupted. Try again.');
  } catch(error) {
    if(article&&!completed){article.previousSibling.remove();article.remove();ask.value=draft;}
    status(error.message,true);
  } finally {
    busy=false;
    for(const item of controls)item.disabled=false;
    if(!document.querySelector('dialog[open]'))ask.focus({preventScroll:true});
  }
}
const repair=byId('repair'), outcomes=byId('outcomes');
const defaultHint=byId('hint').textContent, defaultPrompt=ask.placeholder;
function updateMode(){
  const active=repair.value==='tests';
  byId('evidence').hidden=!active;
  ask.placeholder=active?'Describe the rule and paste the failing function…':defaultPrompt;
  byId('hint').textContent=active
    ? 'Preview the first failure and a comparison. One request. Short · 512 may help but takes longer. Run tests yourself.'
    : byId('think').value==='failure'
      ? 'Starts fast. Paste a failing test or start a follow-up with “Bug:” for Short. Chat cannot run tests.'
      : defaultHint;
}
byId('think').onchange=updateMode;
repair.onchange=()=>{previewDigest=null;updateMode();};
function question(op){
  let question=ask.value;
  const active=repair.value==='tests';
  if(active){
    if(!question.trim())return status('Describe the rule and paste the failing function.',true);
    const lines=outcomes.value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
    if(!lines.length||lines.some(s=>!/^(PASS|FAIL|ERROR)\s+\S/i.test(s))){
      return status('Start each result with PASS, FAIL or ERROR followed by the input and expected result.',true);
    }
    const failed=lines.find(s=>!/^PASS\s/i.test(s));
    if(!failed)return status('All supplied checks pass. Try independent boundary cases before retrying.');
    const other=lines.find(s=>/^PASS\s/i.test(s))||lines.find(s=>s!==failed);
    if(!other)return status('Add a second, distinct example for comparison.',true);
    question=['Bug: Correct the function below using these reviewed test results.',question,failed,other,
      'Trace the failure, fix the general rule and preserve the signature. Return only the corrected function.'].join('\n');
  }
  return run({op,question,draft:ask.value,repair:active,mode:byId('mode').value,think:byId('think').value,preview:previewDigest});
}
byId('question').onsubmit=e=>{e.preventDefault();question('send');};
byId('preview').onclick=()=>{if(ask.reportValidity())question('preview');};
byId('kind').onchange=()=>{byId('scope-box').hidden=byId('kind').value!=='fix';};
byId('remember').onsubmit=e=>{
  e.preventDefault();
  const kind=byId('kind').value;
  const scope=kind==='fix'?byId('scope').value.trim()||undefined:undefined;
  run({op:'save',kind,scope,text:byId('note').value,original:reviewing});
};
byId('reset').onclick=()=>run({op:'reset'});
async function readPower(){
  const button=byId('power-refresh');
  button.disabled=true;
  byId('power-current').textContent='Checking Jetson…';
  for(const id of ['power-thermal','power-modes','power-masks','power-notes'])byId(id).replaceChildren();
  try{
    const response=await fetch('/api',{method:'POST',headers:{'X-Session':key,'Content-Type':'application/json'},
      body:JSON.stringify({op:'power_status'})});
    if(!response.ok)throw Error('Power status unavailable. Check the session.');
    const {power:info,error}=await response.json();
    if(error)throw Error(error);
    byId('power-current').textContent=info.mode+' · '+info.ceiling+' GPU ceiling';
    byId('power-thermal').textContent=info.thermal;
    byId('power-modes').replaceChildren(...info.modes.map(mode=>element('li',mode)));
    byId('power-masks').textContent='Modes using the same GPU clusters · '+info.same_mask.join(', ');
    byId('power-notes').replaceChildren(...info.notes.map(note=>element('p',note)));
  }catch(error){
    byId('power-current').textContent=error.message;
  }finally{
    button.disabled=false;
  }
}
byId('power').onclick=()=>{
  byId('power-panel').showModal();
  if(!byId('power-refresh').disabled)readPower();
};
byId('power-refresh').onclick=readPower;
ask.onkeydown=e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229) {
    e.preventDefault();byId('question').requestSubmit();
  }
};
if(key)run({op:'state'});
else {
  byId('privacy').textContent='Open the full private link from the launcher to start chatting.';
  for(const item of controls)item.disabled=true;
}
