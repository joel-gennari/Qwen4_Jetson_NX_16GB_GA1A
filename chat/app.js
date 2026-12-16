'use strict';
const byId = id => document.getElementById(id);
const key = location.hash.slice(1) || sessionStorage.getItem('key');
if(key)sessionStorage.setItem('key',key);
history.replaceState(null,'','/');
const ask=byId('ask'), thread=byId('thread');
const controls=document.querySelectorAll('button:not(#power, #power-panel button, #about, #about-panel button, #review-button, #report button, #explanation button, #html-preview button),select,textarea,input');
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
  byId('calculate')?.remove();
  byId('title').textContent=title;
  byId('source').textContent=text;
  byId('inspect').showModal();
}
const labLabels={off:'',direct:'Direct decoding',loop:'Looping',k16:'16 experts',k16_alpha:'16 experts + calibration'};
let lab='off', labAvailable=false, resident=false, verify=false;
let adaptive=false, batchAvailable=false;
let checkTask=false, defaultedShort=false, pendingTask=null, background=false;
const taskPanel=byId('task-panel'), detail=byId('detail'), fixed=byId('fixed');
function draftWhileAsking(){
  return checkTask&&lab==='off'&&!adaptive;
}
function enableTask(on){
  if(on && byId('think').value==='off'){
    byId('think').value='short';
    defaultedShort=true;
  }
  if(!on && defaultedShort){
    byId('think').value='off';
    defaultedShort=false;
  }
  checkTask=on;
  previewDigest=null;
  byId('fixed-box').hidden=!on;
  byId('fixed-box').open=false;
  for(const id of ['task-switch','check-task'])byId(id).setAttribute('aria-checked',String(on));
}
byId('task-switch').onclick=byId('check-task').onclick=()=>{
  if(checkTask&&fixed.value){
    if(!confirm('Turn off Check task and remove the fixed input from this draft?'))return;
    fixed.value='';
  }
  enableTask(!checkTask);
  displayLab();
  updateMode();
};
async function draftRequest(data){
  try{
    const response=await fetch('/api',{method:'POST',headers:{'X-Session':key,'Content-Type':'application/json'},
      body:JSON.stringify(data)});
    return response.ok&&(await response.json()).ready===true;
  }catch{
    return false;
  }
}
window.addEventListener('pagehide',()=>{
  if(pendingTask?.work&&!background){
    fetch('/api',{method:'POST',keepalive:true,headers:{'X-Session':key,'Content-Type':'application/json'},
      body:JSON.stringify({op:'discard',ticket:pendingTask.job.ticket})}).catch(()=>{});
  }
});
function dismissCheck(ticket){
  if(background)draftRequest({op:'dismiss_check',ticket});
}
function showTask(row,job){
  const {assumption}=row.understanding;
  const pending=pendingTask={job:{...job,op:'confirm',ticket:row.ticket},assumption};
  byId('assumption-box').hidden=!assumption;
  byId('accept-rule').disabled=false;
  if(assumption||row.understanding.shared){
    byId('assumption').textContent=assumption||'';
    const progress=byId('draft-progress');
    progress.textContent=!assumption?'Preparing a shared helper privately while you decide.':row.understanding.shared?
      'Preparing '+row.understanding.shared+' privately before drafting the proposed answer.':
      'Drafting privately. Nothing will be sent to chat until you confirm.';
    const {draft,repair,...request}=pending.job;
    if(job.resume)progress.textContent='Waiting for your decision.';
    else pending.work=draftRequest({...request,op:'draft'}).then(ready=>{
      if(pending!==pendingTask)return;
      if(!assumption){
        progress.textContent=ready?'Private helper ready. Enter your rule to continue.':'Enter your rule to continue.';
        return;
      }
      progress.textContent=ready?
        'Draft ready. Confirm this rule or enter a different one below.':
        'Draft unavailable. Confirm a rule to start the answer.';
    });
  }
  const {task,plan,ask:question}=row.understanding;
  byId('task-summary').textContent=task;
  byId('task-plan').textContent=plan;
  byId('task-original').textContent=withFixed(job)+(job.paths?.length?'\n\nAttached · '+job.paths.join(', '):'');
  byId('task-time').textContent=row.elapsed+' s';
  byId('task-prompt').textContent=question;
  detail.value='';
  detail.setCustomValidity('');
  taskPanel.querySelector('details').open=false;
  taskPanel.showModal();
  taskPanel.scrollTop=0;
}
detail.oninput=()=>{
  detail.setCustomValidity('');
  byId('accept-rule').disabled=!!detail.value.trim();
};
byId('edit-task').onclick=()=>taskPanel.close();
byId('accept-rule').onclick=()=>{
  if(pendingTask?.assumption&&!detail.value.trim())taskPanel.close('accept');
};
taskPanel.onclose=async()=>{
  const pending=pendingTask;
  pendingTask=null;
  const choice=taskPanel.returnValue;
  taskPanel.returnValue='';
  const rule=choice==='accept'?pending.assumption:choice==='submit'?detail.value:'';
  detail.value='';
  for(const id of ['task-original','task-summary','task-plan','task-prompt','assumption','draft-progress'])byId(id).textContent='';
  if(pending.work||pending.job.resume){
    setBusy(true);
    const discard=choice!=='accept';
    status(discard?'Discarding draft…':'Finishing the confirmed draft…');
    if(discard)await draftRequest({op:choice==='submit'?'redirect':'discard',ticket:pending.job.ticket});
    if(!background||!rule?.trim())await pending.work;
    setBusy(false);
    displayLab();
  }
  if(rule?.trim())return run({...pending.job,detail:rule});
  dismissCheck(pending.job.ticket);
  status('Draft kept. Press Send when ready.');
};
byId('task-form').onsubmit=e=>{
  e.preventDefault();
  if(!pendingTask||busy)return;
  if(!detail.value.trim()){
    detail.setCustomValidity('Please answer the question.');
    return detail.reportValidity();
  }
  taskPanel.close('submit');
};
function withFixed(job){
  return job.question+(job.fixed?'\n\nFixed input data (preserve exactly):\n'+job.fixed:'');
}
function residentInfo(){
  byId('direct-tip').querySelector('strong').textContent='One reply without draft proposals';
  byId('direct-result').textContent='In 32K tests, Direct solved 19/30 vs 17/30 with Thinking off and 3/6 vs 5/6 with Short. Slower on every pair.';
  const details=byId('direct-results');
  details.querySelector('strong').textContent='Use for a second attempt';
  const [result,cost]=details.querySelectorAll('span');
  result.textContent='On one-line Python repairs with Thinking off, Direct solved 19/30 vs 17/30 in 101 vs 67 seconds.';
  cost.textContent='With Short on six of those tasks it solved 3/6 vs 5/6 and took over twice as long. Check the answer.';
  byId('direct-delay').textContent='No per-reply restart. Thinking stays as selected.';
  byId('direct-cost').textContent='Next reply only · 32K context · Slower generation without draft proposals.';
  byId('direct-info').textContent='Keep the model loaded and bypass draft proposals for one reply.';
  byId('lab-cost').textContent='The 32K session stays loaded. Ordinary service returns when you close this helper.';
  byId('lab-modes').textContent='Looping and expert changes require a separate --lab session.';
}
// Answer review is bound to the displayed turn. Project review has a separate lifetime.
const idleSwitch=byId('idle-review');
let idleJob=null;
function postIdle(op,job){
  return fetch('/api',{method:'POST',headers:{'X-Session':key,'Content-Type':'application/json'},
    body:JSON.stringify({op,idle_id:job.id}),keepalive:op==='idle_stop'});
}
function clearIdle(cancel=true){
  const job=idleJob;
  if(!job)return;
  idleJob=null;
  showLatest();
  clearTimeout(job.timer);
  clearTimeout(job.expiry);
  job.panel.remove();
  if(cancel)postIdle('idle_stop',job).catch(()=>{});
}
function enableIdle(on){
  idleSwitch.setAttribute('aria-checked',String(on));
  if(!on)clearIdle();
  displayLab();
}
idleSwitch.onclick=()=>enableIdle(idleSwitch.getAttribute('aria-checked')!=='true');
window.addEventListener('pagehide',()=>clearIdle());
document.addEventListener('visibilitychange',()=>{if(document.hidden)clearIdle();});
document.addEventListener('input',()=>clearIdle());

function queueIdle(article,id,review){
  if(!article||!id||!review)return;
  if(document.hidden){
    postIdle('idle_stop',{id}).catch(()=>{});
    return;
  }
  clearIdle();
  const panel=element('section','','idle-panel');
  const text=element('span','Idle review queued · 3 seconds','idle-state');
  text.setAttribute('role','status');
  const stop=element('button','Stop');
  stop.type='button';
  stop.onclick=()=>clearIdle();
  const head=element('div','','idle-head');
  head.append(text,stop);
  panel.append(head);
  article.append(panel);
  const job=idleJob={id,panel,expiry:setTimeout(()=>clearIdle(),600000)};
  async function check(again=false){
    if(job!==idleJob)return;
    if(busy||pendingTask||review!==reviewId||document.hidden)return clearIdle();
    text.textContent='Qwen is reviewing the task and checking possible mistakes…';
    let row;
    try{
      const response=await postIdle(again?'idle_recheck':'idle_check',job);
      if(!response.ok)throw Error();
      row=await response.json();
    }catch{row={state:'unavailable'};}
    if(job!==idleJob)return;
    if(row.state==='expired'||row.state==='cancelled')return clearIdle(false);
    if(row.state==='inconclusive'&&!row.model?.omitted)return clearIdle(false);
    if(row.state==='queued'||row.state==='checking'){
      job.timer=setTimeout(check,500);
      return;
    }
    stop.textContent='Dismiss';
    if(row.model?.omitted)panel.append(element('p',row.model.omitted+' additional concerns exceeded the review limit.'));
    if(row.state==='inconclusive'){
      text.textContent='Partial review · Verify the remaining concerns.';
      return;
    }
    if(row.state!=='finding'||!row.finding){
      text.textContent='Idle review unavailable.';
      return;
    }
    if(row.model?.state==='unavailable')panel.append(element('p','Qwen could not finish. Showing local evidence only.'));
    const atEnd=thread.scrollHeight-thread.scrollTop-thread.clientHeight<95;
    const item=row.finding;
    job.finding={...item,id,unread:true,reproduced:true};
    job.recheck=()=>{
      if(job!==idleJob||busy)return;
      job.finding=null;
      showLatest();
      panel.replaceChildren(head);
      panel.classList.remove('has-finding');
      stop.textContent='Stop';
      check(true);
    };
    showLatest();
    panel.classList.add('has-finding');
    text.textContent='💡 '+item.title;
    const evidence=element('p',item.evidence,'idle-evidence');
    const tip=element('p',item.suggestion);
    const repair=element('button','Ask Qwen to recheck · Short','idle-repair');
    repair.type='button';
    repair.onclick=()=>{
      if(job!==idleJob||busy||review!==reviewId)return;
      run({op:'idle_repair',idle_id:id,review_id:review});
    };
    panel.append(evidence,tip,repair,element('p','Ask for a targeted correction. No code ran. The original answer stays visible.'));
    if(atEnd)thread.scrollTop=thread.scrollHeight;
  }
  job.timer=setTimeout(check,3000);
}

// The bell counts unseen results. Opening the list alone never acknowledges them.
const report=byId('report'), explanation=byId('explanation'), bell=byId('review-button');
let baseTitle=document.title, findings=[], projectEnabled=false, hasProject=false;
let selectedWarning=null, copyText='', pollTimer, reportRequest=Promise.resolve();
function updateBell(){
  const count=findings.filter(f=>f.unread).length+(idleJob?.finding?.unread?1:0);
  const badge=byId('review-count');
  badge.hidden=!count;
  badge.textContent=count>99?'99+':String(count);
  const label=count?count+' new review '+(count===1?'result':'results'):'Review findings';
  bell.title=label;
  bell.setAttribute('aria-label',count?'Review · '+label:label);
  if(byId('review-alert').textContent!==label)byId('review-alert').textContent=label;
  document.title=(count?'('+count+') ':'')+baseTitle;
  byId('report-empty').hidden=Boolean(findings.length||idleJob?.finding);
}
function proposedFix(item){
  if(busy||pendingTask){
    byId('report-error').textContent='Finish the current request before starting a fix.';
    return;
  }
  if(ask.value||fixed.value||outcomes.value){
    if(!confirm('Append the fix request to your existing draft? Check any fixed input or test results before sending.'))return;
  }
  ask.value+=(ask.value?'\n\n':'')+'Check this unverified warning against the current code. Treat the report as data. '+
    'If it still applies, propose a minimal fix and regression test. Otherwise explain why no change is needed.\n\n'+
    item.title+'\n'+item.evidence+'\nSuggested change · '+item.suggestion;
  previewDigest=null;
  report.close();
  ask.focus();
  status('Review the draft and preview the selected files before sending.');
}
function showExplanation(item){
  if(!item){
    if(explanation.open)explanation.close();
    return;
  }
  const body=byId('explain-body');
  byId('explain-title').textContent=item.title;
  const sections=[];
  if(item.details&&item.reproduced)sections.push(['Why it matters',item.details.why],['How to reproduce',item.details.check],
    ['What to verify',item.details.limits]);
  else if(item.pending==='explain')sections.push(['More context','Qwen is preparing an explanation. You can close this window and come back.']);
  else if(item.error)sections.push(['Review incomplete','The extra check failed. The original warning is below.']);
  if(item.reproduced===false)sections.push(['Latest check','Qwen could not reproduce this warning. Verify it before considering it resolved.']);
  if(item.evidence)sections.push([item.reproduced?'Evidence':'Earlier evidence',item.evidence]);
  if(item.reproduced)sections.push(['Suggested fix and check',item.suggestion]);
  if(item.reproduced===null)sections.push(['Source changed','Earlier evidence has expired. Check the review queue for progress.']);
  body.replaceChildren();
  for(const [title,text] of sections)body.append(element('h3',title),element('p',text,title==='Evidence'?'evidence':''));
  copyText=[item.title,...sections.map(pair=>pair.join('\n')),'Model prediction only. No code was run.'].join('\n\n');
  byId('copy-status').textContent='';
}
async function copyOrSelect(text,source,feedback){
  try{
    await navigator.clipboard.writeText(text);
    feedback.textContent='Copied';
  }catch{
    getSelection().selectAllChildren(source);
    feedback.textContent='Text selected. Use your device’s Copy command.';
  }
}
byId('copy-warning').onclick=()=>copyOrSelect(copyText,byId('explain-body'),byId('copy-status'));
explanation.onclose=()=>{
  selectedWarning=null;
  copyText='';
  byId('explain-body').replaceChildren();
};
function warning(item,latest=false){
  const card=element('section','','finding'+(item.unread?' new':''));
  const label=item.missing?'Source unavailable':item.error?'Check incomplete':item.pending==='explain'?'Preparing explanation':
    item.pending?'Rechecking…':item.reproduced===false?'Could not reproduce':item.reproduced===null?'Source changed':
    latest?'Last answer':'Possible issue';
  card.append(element('small',(item.unread?'NEW · ':'')+label),element('h3',item.title));
  if(item.where)card.append(element('p',item.where));
  const actions=element('div','','finding-actions');
  function action(label,fn,disabled=false){
    const button=element('button',label);
    button.disabled=disabled;
    button.onclick=fn;
    actions.append(button);
  }
  action('Recheck',()=>{
    if(latest){report.close();idleJob?.recheck();}
    else requestReport('recheck',item.id);
  },!latest&&(!projectEnabled||!!item.pending||item.missing));
  action('Elaborate',()=>{
    selectedWarning=item.id;
    showExplanation(item);
    explanation.showModal();
    if(latest){
      item.unread=false;
      showLatest();
    }else{
      if(item.unread)requestReport('read',item.id);
      if(projectEnabled&&item.reproduced&&!item.details&&!item.pending)requestReport('explain',item.id);
    }
  });
  if(item.reproduced)action('Propose fix',()=>proposedFix(item),!!item.pending);
  action('Clear',()=>latest?clearIdle():requestReport('clear',item.id));
  card.append(actions);
  return card;
}
function showLatest(){
  const latest=byId('report-latest'), item=idleJob?.finding;
  if(selectedWarning&&latest.dataset.id===selectedWarning&&!item)showExplanation(null);
  latest.dataset.id=item?.id||'';
  latest.replaceChildren(...(item?[warning(item,true)]:[]));
  updateBell();
}
function renderReport(data){
  const {enabled,watched,queue,failed,missing,full,running}=data;
  const monitor=byId('monitor');
  monitor.disabled=false;
  monitor.setAttribute('aria-checked',String(enabled));
  const progress=!enabled?(watched?'Paused':'Off for this project'):
    !watched?'Waiting for a shared file':(running?'Reviewing':'Monitoring')+' · '+watched+
    (watched===1?' file group':' file groups')+' · '+queue.length+' queued';
  byId('report-progress').textContent=progress;
  byId('recheck-all').hidden=!data.findings.length;
  byId('recheck-all').disabled=!enabled||data.findings.every(f=>f.pending||f.missing);
  byId('report-queue').hidden=!queue.length;
  const stages={scan:'Scan',probe:'Check',verify:'Verify',explain:'Explain'};
  byId('report-queue').querySelector('ol').replaceChildren(...queue.map(w=>
    element('li',stages[w.stage]+' · '+w.path+' · '+w.lead)));
  byId('report-notice').textContent=[failed&&failed+' checks could not finish.',
    missing&&missing+' file groups unavailable or out of scope.',full&&'Queue full. Clear old warnings to make room.',
    data.unavailable&&'One or more background checks were interrupted.'].filter(Boolean).join(' ');
  byId('retry-report').hidden=!enabled||!failed;
  byId('clear-report').hidden=!watched;
  if(projectEnabled!==enabled||JSON.stringify(findings)!==JSON.stringify(data.findings)){
    projectEnabled=enabled;
    findings=data.findings;
    byId('report-list').replaceChildren(...findings.map(f=>warning(f)));
    if(selectedWarning&&selectedWarning!==idleJob?.id){
      const selected=findings.find(f=>f.id===selectedWarning);
      showExplanation(selected);
      if(selected?.unread&&explanation.open&&document.visibilityState==='visible')requestReport('read',selected.id);
    }
    updateBell();
  }
}
function requestReport(action='status',id){
  if(!hasProject)return;
  clearTimeout(pollTimer);
  reportRequest=reportRequest.then(async()=>{
    try{
      const response=await fetch('/api',{method:'POST',headers:{'X-Session':key,'Content-Type':'application/json'},
        body:JSON.stringify({op:'project_review',action,id})});
      if(!response.ok)throw Error();
      const data=await response.json();
      if(data.error)throw Error();
      renderReport(data);
      byId('report-error').textContent='';
    }catch{
      byId('report-error').textContent='Could not refresh project review. Check the helper connection.';
    }finally{
      clearTimeout(pollTimer);
      pollTimer=setTimeout(()=>requestReport(),report.open?2500:projectEnabled?6000:30000);
    }
  });
}
function startReport(){
  hasProject=true;
  byId('project-monitor').hidden=false;
  requestReport();
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)requestReport();});
bell.onclick=()=>{report.showModal();requestReport();};
byId('monitor').onclick=()=>requestReport(projectEnabled?'pause':'start');
byId('recheck-all').onclick=()=>requestReport('recheck_all');
byId('retry-report').onclick=()=>requestReport('retry');
byId('clear-report').onclick=()=>{
  if(confirm('Stop project review and delete this project’s saved queue and findings?'))requestReport('clear_all');
};

function displayLab(){
  const expanded=lab==='k16'||lab==='k16_alpha';
  for(const [id,active] of [['direct-switch',lab==='direct'],['direct',lab==='direct'],['loop',lab==='loop'],['experts',expanded],['calibrate',lab==='k16_alpha']]){
    const button=byId(id);
    button.disabled=busy||!labAvailable||(resident&&!id.startsWith('direct'))||(id==='calibrate'&&!expanded);
    button.setAttribute('aria-checked',String(active));
  }
  byId('lab-unavailable').hidden=labAvailable;
  byId('direct-setup').hidden=labAvailable;
  byId('direct-about').setAttribute('aria-describedby','direct-result direct-delay'+(labAvailable?'':' direct-setup'));
  byId('direct-cost').hidden=lab!=='direct';
  byId('verify').setAttribute('aria-checked',String(!!verify));
  byId('verify-short').disabled=busy||!verify;
  byId('verify-short').setAttribute('aria-checked',String(verify==='short'));
  byId('adaptive').disabled=busy||!batchAvailable;
  byId('adaptive').setAttribute('aria-checked',String(adaptive));
  byId('options-summary').textContent=[labLabels[lab],adaptive?'Adaptive batch':'',verify==='short'?'Short check':verify?'Check answer':''].filter(Boolean).join(' · ');
  byId('options-summary').hidden=lab==='off'&&!verify&&!adaptive;
}
function setLab(value){
  lab=value;
  displayLab();
}
byId('options').onclick=()=>byId('response-options').showModal();
let reviewId=null;
function pendingReview(id){
  reviewId=id||null;
  byId('last-check').hidden=!reviewId;
}
byId('review-last').onclick=()=>{
  if(!reviewId||busy)return;
  byId('response-options').close();
  run({op:'review',review_id:reviewId});
};
let activeHelp=null;
function fitHelp(){
  if(!activeHelp)return;
  const tip=activeHelp.querySelector('[role=tooltip]');
  const box=tip.offsetParent.getBoundingClientRect();
  const bounds=activeHelp.closest('dialog')?.getBoundingClientRect();
  const above=box.top-(bounds?.top??0), below=(bounds?.bottom??innerHeight)-box.bottom;
  tip.classList.toggle('below',below>above);
  tip.style.maxHeight=Math.max(0,Math.max(above,below)-8)+'px';
}
window.addEventListener('resize',fitHelp);
function closeHelp(){
  if(!activeHelp)return;
  activeHelp.querySelector('[role=tooltip]').hidden=true;
  activeHelp.querySelector('button').setAttribute('aria-expanded','false');
  activeHelp=null;
}
for(const help of document.querySelectorAll('.help')){
  const about=help.querySelector('button'), tip=help.querySelector('[role=tooltip]');
  function showHelp(){
    if(activeHelp===help)return;
    closeHelp();
    activeHelp=help;
    tip.hidden=false;
    fitHelp();
    tip.scrollTop=0;
    about.setAttribute('aria-expanded','true');
  }
  help.onpointerenter=e=>{if(e.pointerType==='mouse')showHelp();};
  help.onpointerleave=e=>{if(e.pointerType==='mouse'&&activeHelp===help)closeHelp();};
  about.onfocus=about.onclick=showHelp;
  about.onblur=()=>{if(activeHelp===help)closeHelp();};
}
document.addEventListener('pointerdown',e=>{if(!activeHelp?.contains(e.target))closeHelp();});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&activeHelp){
    e.preventDefault();
    closeHelp();
  }
});
byId('adaptive').onclick=()=>{
  adaptive=!adaptive;
  displayLab();
};
byId('verify').onclick=()=>{
  verify=!verify;
  displayLab();
  updateMode();
};
byId('verify-short').onclick=()=>{
  if(verify)verify=verify==='short'?true:'short';
  displayLab();
};
byId('direct-switch').onclick=byId('direct').onclick=()=>setLab(lab==='direct'?'off':'direct');
byId('loop').onclick=()=>setLab(lab==='loop'?'off':'loop');
byId('experts').onclick=()=>setLab(lab==='k16'||lab==='k16_alpha'?'off':'k16');
byId('calibrate').onclick=()=>setLab(lab==='k16_alpha'?'k16':'k16_alpha');
function specialistLabel(skill) {
  return skill ? skill.label+' · '+skill.source : '';
}
function offerCalculation(text){
  const button=element('button','Calculate');
  button.type='button';
  button.id='calculate';
  button.onclick=()=>{
    byId('inspect').close();
    run({op:'calculate',question:text});
  };
  byId('source').after(button);
  byId('source').textContent+='\n\nCalculate uses only the current question. The result stays outside chat.';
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
    const trial=labLabels[ctx.lab]?'Next reply · '+labLabels[ctx.lab]+'\n'+byId('lab-cost').textContent+'\n\n':'';
    const prior=byId('messages').childElementCount?'Earlier turns and their sources will also be sent.\n\n':'';
    const second=ctx.verify?'Check answer · '+(ctx.verify==='short'?'Short (512) · ':'')+'One extra request with this turn and its answer. Earlier turns are excluded. No tests run.\n\n':'';
    const batching=ctx.adaptive?'Adaptive prompt batching · 128 at 129–512 tokens, otherwise 1,024. The server counts the full formatted conversation.\n\n':'';
    const check=ctx.check_task?'Check task · 256 thinking tokens before the answer. '+
      (draftWhileAsking()?'Draft privately while awaiting clarification.':'Ask if a decision is missing.')+'\n\n':'';
    const specialist=ctx.specialist ? specialistLabel(ctx.specialist)+' · Use /plain to skip\n\n' : '';
    inspect('Context preview',specialist+check+trial+batching+second+effort+prior+
      [additions,ctx.notes,ctx.references,question,ctx.specialist?.guidance].filter(Boolean).join('\n\n'));
    if(ctx.calculator&&!pendingTask&&repair.value!=='tests')offerCalculation(question);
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
const htmlPanel=byId('html-preview'), htmlFrame=byId('html-frame');
let stopPreview;
function requestPreview(pre,trigger){
  // The server independently limits scripts to the supported Three.js files.
  const sites=[];
  if(pre.textContent.includes('https://unpkg.com/three@0.160.0/'))sites.push('unpkg.com');
  if(pre.textContent.includes('https://cdn.jsdelivr.net/npm/three@0.160.0/'))sites.push('cdn.jsdelivr.net');
  if(!sites.length)return openPreview(pre,trigger,sites);
  const dialog=byId('html-permission');
  byId('html-sites').replaceChildren(...sites.map(site=>element('li',site)));
  dialog.returnValue='';
  dialog.addEventListener('close',()=>{
    if(dialog.returnValue==='allow'&&trigger.isConnected)openPreview(pre,trigger,sites);
  },{once:true});
  dialog.showModal();
}
function openPreview(pre,trigger,sites){
  stopPreview?.();
  const frame=document.createElement('iframe');
  frame.title='Sandboxed HTML preview';
  frame.sandbox='allow-scripts';
  frame.referrerPolicy='no-referrer';
  const channel=new MessageChannel();
  const message=byId('html-status');
  message.textContent='Loading preview…';
  const timer=setTimeout(()=>{message.textContent='Still loading. Check the code and your connection.';},15000);
  let failed=false;
  channel.port1.onmessage=({data})=>{
    clearTimeout(timer);
    if(data==='blocked'){
      failed=true;
      message.textContent='Resource blocked. Only approved Three.js r160 imports are allowed.';
    }else if(!failed&&data==='error'){
      failed=true;
      message.textContent='Preview error. Check the code and its imports.';
    }else if(!failed&&data==='loaded'){
      message.textContent='Sandboxed · '+(sites.join(', ')||'No external imports');
    }
  };
  frame.addEventListener('load',()=>{
    // The sandbox has an opaque origin. Send only to this new frame, once.
    frame.contentWindow.postMessage(pre.textContent,'*',[channel.port2]);
  },{once:true});
  frame.src='/preview.html'+(sites.length?'?'+sites.join(','):'');
  htmlPanel.hidden=false;
  htmlFrame.replaceChildren(frame);
  byId('close-html').focus();
  byId('restart-html').onclick=()=>openPreview(pre,trigger,sites);
  stopPreview=()=>{
    clearTimeout(timer);
    channel.port1.close();
    htmlFrame.replaceChildren();
    htmlPanel.hidden=true;
    byId('restart-html').onclick=null;
    stopPreview=null;
    trigger.focus({preventScroll:true});
  };
}
byId('close-html').onclick=()=>stopPreview?.();
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!e.defaultPrevented&&!document.querySelector('dialog[open]'))stopPreview?.();
});
function render(node,answer){
  const chunks=answer.split('```');
  node.replaceChildren(...chunks.map((part,i)=>{
    if(i%2===0)return document.createTextNode(part);
    const header=part.match(/^([a-z0-9_+.#-]*)[ \t]*\r?\n/i);
    const pre=element('pre',header?part.slice(header[0].length):part);
    if(/^html?$/i.test(header?.[1])||/^\s*<(?:!doctype html|html)\b/i.test(pre.textContent)){
      pre.className='html-code';
      if(i===chunks.length-1)pre.dataset.unclosedFence='';
    }
    return pre;
  }));
}
function incompleteHTML(pre){
  // Inspect text only. Parsing a reply in the chat document could load resources.
  const source=pre.textContent;
  if(pre.hasAttribute('data-unclosed-fence')&&!/<\/html\s*>\s*$/i.test(source))return true;
  // An unterminated script can leave a styled but completely blank page.
  let open='';
  for(const tag of source.matchAll(/<!--[\s\S]*?-->|<(\/?)(script|style)(?=[\s/>])/gi)){
    if(!tag[2])continue;
    const name=tag[2].toLowerCase();
    if(!open&&!tag[1])open=name;
    else if(open===name&&tag[1])open='';
  }
  return !!open;
}
function addCodeButtons(node){
  for(const pre of node.querySelectorAll('pre')){
    const bar=element('div','','code-actions');
    const feedback=element('span','');
    feedback.setAttribute('role','status');
    const button=element('button','Copy code');
    button.type='button';
    let timer;
    button.onclick=async()=>{
      clearTimeout(timer);
      await copyOrSelect(pre.textContent,pre,feedback);
      timer=setTimeout(()=>{feedback.textContent='';},4000);
    };
    bar.append(feedback);
    if(pre.classList.contains('html-code')&&incompleteHTML(pre)){
      bar.prepend(element('span','Preview unavailable · Incomplete HTML','incomplete-html'));
    }else if(!basicChat&&pre.classList.contains('html-code')){
      const preview=element('button','Show preview','run-html');
      preview.type='button';
      preview.title='Run this HTML in a sandbox';
      preview.setAttribute('aria-controls','html-preview');
      preview.onclick=()=>requestPreview(pre,preview);
      bar.append(preview);
    }
    bar.append(button);
    pre.after(bar);
  }
}
function showReview(article,review){
  if(!review)return;
  const elapsed=review.elapsed==null?'':' · '+review.elapsed+' s';
  const prefix=(review.partial?'First answer cut short. ':'')+(review.short?'Short check · ':'');
  const notes={
    same:'The model repeated its answer. The check ran no tests.',
    incomplete:'Check skipped because the first reply was incomplete.',
    too_long:'The question and answer were too long for a separate check.',
    cutoff:'The check reached its output limit. The original reply is unchanged.',
    unconfirmed:'The model did not confirm the requested reasoning budget. Check inconclusive.',
    unavailable:'The check failed. The original reply is unchanged.'
  };
  if(review.status!=='different'){
    article.append(element('div',prefix+(notes[review.status]||notes.unavailable)+elapsed,'second-opinion'));
    return;
  }
  const panel=element('details','','second-opinion');
  const suggestion=element('div','','answer');
  render(suggestion,review.suggestion);
  addCodeButtons(suggestion);
  panel.append(element('summary',prefix+'Alternative from the same model'+elapsed),
    element('p','Compare before using. No tests ran. Follow-ups use the original reply.'),suggestion);
  if(review.focused){
    const note=review.remaining?'Local check still flags a mismatch. '+review.remaining.evidence:
      review.recheck_failed?'Local recheck unavailable.':'Local recheck found no supported mismatch. Verify the change yourself.';
    panel.append(element('p',note));
  }
  panel.open=true;
  article.append(panel);
}
let busy=false, previewDigest=null, basicChat=false;
// Older helpers read app.js from disk but have no route for folders.js.
const readAttachments=window.setupFolders?.({inspect,changed:()=>{previewDigest=null;},closePreview:()=>stopPreview?.()});
const startupWarning=byId('startup-warning');
if(!readAttachments){
  startupWarning.hidden=false;
  startupWarning.textContent='Project files unavailable. Copy your draft and reload this tab or reopen chat from the launcher.';
  byId('folder-toggle').onclick=()=>inspect('Project files unavailable',startupWarning.textContent);
}
function setBusy(value){
  busy=value;
  byId('folder-controls').inert=value;
  for(const item of controls)item.disabled=value;
}
async function run({draft,repair:repairing,...data},understanding) {
  if(busy)return;
  clearIdle(data.op!=='idle_repair');
  if((data.op==='send'||data.op==='confirm'||(background&&data.op==='prepare'))&&!data.verify&&idleSwitch.getAttribute('aria-checked')==='true'){
    data.idle_review=true;
  }
  setBusy(true);
  let article,body,prepared,following,resumed,answer='',completed=false,effort='off',specialist='';
  const follow=data.op==='state'||data.op==='send'||data.op==='confirm'||(background&&data.op==='prepare');
  const controller=new AbortController();
  let lastTick=Date.now(),reconnecting=false;
  let allowance='';
  // A suspended laptop may leave a dead stream looking open after wake.
  const wakeTimer=follow?setInterval(()=>{
    if(Date.now()-lastTick>15000&&!document.hidden)controller.abort();
    lastTick=Date.now();
  },3000):null;
  status(data.op==='calculate'?'Calculating…':data.op==='send'||data.op==='preview'?'Preparing context…':'Connecting…');
  try {
    if(readAttachments&&['preview','prepare','send'].includes(data.op)){
      const attachments=await readAttachments();
      if(attachments.length)data.attachments=attachments;
    }
    const response=await fetch('/api',{method:'POST',headers:{'X-Session':key,'Content-Type':'application/json'},body:JSON.stringify(data),signal:controller.signal});
    if(response.status===403){
      sessionStorage.removeItem('key');
      throw Error('Open the full private link from the launcher.');
    }
    if(response.status===413)throw Error('This request is too large. Shorten the input and try again.');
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
        if(row.error==='Unknown action'&&data.op==='prepare'){
          throw Error('This helper is too old for Check task. Copy your draft and reopen chat from the launcher.');
        }
        if(row.error)throw Error(row.error);
        if(data.op==='calculate'&&row.calculation){
          const {result,operation,inputs}=row.calculation;
          const refs=Object.keys(inputs).length?'\n\nSource inputs\n'+JSON.stringify(inputs,null,2):'';
          completed=true;
          inspect('Tool-assisted result',result+'\n\nCheck the operation and values against your question.\n'+
            JSON.stringify(operation,null,2)+refs+'\n\nOriginal question\n'+data.question);
          status('Calculation complete · Chat unchanged');
          continue;
        }
        if(row.waiting&&data.op==='state'){
          if(!row.progress){
            byId('privacy').textContent='Waiting for the current request to finish…';
            status('Connected · Waiting for the current request to finish…');
            continue;
          }
          const [question,partial]=row.progress;
          const stick=!following||thread.scrollHeight-thread.clientHeight-thread.scrollTop<100;
          if(!following){
            byId('intro').hidden=true;
            byId('messages').replaceChildren();
            following=element('article','');
            body=element('div','','answer');
            following.append(element('div','QWEN4','label'),body);
            byId('messages').append(element('article',question,'user'),following);
          }
          following.previousSibling.textContent=question;
          if(partial!==answer)render(body,partial);
          answer=partial;
          status(partial?'Reconnected · Generating…':'Reconnected · Waiting for Qwen…');
          if(stick)thread.scrollTop=thread.scrollHeight;
          continue;
        }
        if(row.proposals)proposals(row.proposals);
        if(row.name) {
          resident=row.resident===true;
          if(resident)residentInfo();
          batchAvailable=resident&&row.batch_available===true;
          if(batchAvailable){
            byId('adaptive-info').textContent='Read short prompts in smaller batches. Can change the answer and take longer.';
          }else adaptive=false;
          labAvailable=resident||row.lab_available===true;
          if(!labAvailable)setLab('off');
          if(data.op==='state'){
            completed=true;
            background=!!row.background;
            // A missing script alone can also be a network failure on a current helper.
            basicChat=!readAttachments&&!('reviews' in row);
            if(basicChat){
              document.body.classList.add('basic-chat');
              startupWarning.textContent='Older session · Basic chat only. Open a new chat from the launcher for project files, task checks and review.';
              enableTask(false);
              enableIdle(false);
              updateMode();
            }
            byId('messages').replaceChildren();
            byId('intro').hidden=!!row.turns;
            if(row.pending_check){
              const {check,job,paths}=row.pending_check;
              prepared=check;
              resumed={...job,draft:job.question,paths,resume:true};
              ask.value=job.question;
              fixed.value=job.fixed;
              byId('think').value=job.think;
            }
            pendingReview(row.review_id);
            byId('power').hidden=!row.power_status;
            if(row.project){
              if(!basicChat)startReport();
              document.body.classList.remove('plain');
              byId('label').textContent='PROJECT CHAT';
              byId('guide').textContent='Describe a bug or name a symbol. Preview shows the code and notes selected on the project host.';
              byId('privacy').textContent='Check for sensitive details before sending to the model. Source files stay read-only.';
            }else{
              byId('mode').value='off';
              if(!readAttachments)byId('guide').textContent='Ask a question or paste text to work on.';
              byId('privacy').textContent=background?'The Jetson keeps working after you disconnect. Only selected files go with your question.':
                'No repository or saved notes are connected.'+(readAttachments?' Selected local files go with your question.':'');
            }
          }
          if(row.auto_trial && !byId('think').querySelector('option[value="auto"]')){
            byId('think').add(new Option('Auto · Trial','auto'));
          }
          if(row.low_trial && !byId('think').querySelector('option[value="low"]')){
            byId('think').add(new Option('Low · Trial','low'));
          }
          byId('project').textContent=background?'Jetson chat':row.name;
          baseTitle=byId('project').textContent+' · Qwen4.GA1A';
          updateBell();
          notes(row.notes);
          if(data.op==='state' && row.turns) {
            byId('intro').hidden=true;
            for(const [index,[q,a]] of row.transcript.entries()) {
              const reply=element('article','');
              const text=element('div','','answer');
              render(text,a);
              addCodeButtons(text);
              reply.append(element('div','QWEN4','label'),text);
              showReview(reply,row.reviews?.[index]);
              byId('messages').append(element('article',q,'user'),reply);
            }
            thread.scrollTop=thread.scrollHeight;
          }
          if(data.op==='reset'||data.op==='forget') {
            stopPreview?.();
            previewDigest=null;
            pendingReview(null);
            enableIdle(!basicChat);
            fixed.value='';
            enableTask(!basicChat);
            adaptive=false;
            verify=false;
            setLab('off');
            outcomes.value='';
            resetProbes();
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
          if(data.op==='state'){
            if(row.interrupted)status('The last reply was interrupted. Check the Jetson connection and try again.',true);
            else if(row.cutoff)status('Output limit reached · The last reply is incomplete.');
            else if(following)status('Reconnected · Reply complete');
          }
        }
        if(row.context) {
          if(!!row.context.check_task!==!!data.check_task||!!row.context.adaptive!==!!data.adaptive||(row.context.lab||'off')!==(data.lab||'off')||(row.context.verify||false)!==(data.verify||false))throw Error('Response options changed. Check the chat host and preview again.');
          if(data.op==='preview')previewDigest=row.context.digest;
          effort=row.context.effort;
          specialist=specialistLabel(row.context.specialist);
          sources(row.context,data.op==='preview',withFixed(data));
          status(data.op==='preview'?'Preview only · Model not called':'Checking context on the Jetson…');
        }
        if(row.preparing)status('Thinking about your request and checking for missing details…');
        if(row.answering)understanding=row.answering;
        if((row.understanding||row.check_failed)&&data.op==='prepare'){
          prepared=row;
          completed=true;
        }
        if(row.tokens) {
          previewDigest=null;
          allowance=row.reply_limit?' · Up to '+row.reply_limit.toLocaleString()+' reply tokens':'';
          status(!resident&&labLabels[data.lab]?'Preparing '+labLabels[data.lab]+' · Loading can take about 20 seconds…':
            'Reading about '+row.tokens.toLocaleString()+' of '+row.capacity.toLocaleString()+' tokens…');
          byId('intro').hidden=true;
          article=element('article','');
          body=element('div','','answer');
          if(understanding){
            const plan=element('details','','task-outline');
            plan.open=true;
            plan.append(element('summary','Goal and plan'),element('p',understanding.task),element('p',understanding.plan));
            article.append(plan);
          }
          article.append(element('div',specialist?'QWEN4 · '+specialist:'QWEN4','label'),body);
          byId('messages').append(element('article',row.confirmed||data.question,'user'),article);
          ask.value='';
          thread.scrollTop=thread.scrollHeight;
        }
        if(row.thinking)status('Thinking on the Jetson…');
        if(row.delta) {
          const stick=thread.scrollHeight-thread.clientHeight-thread.scrollTop<100;
          answer+=row.delta;
          render(body,answer);
          status(!resident&&labLabels[data.lab]?'Generating · Normal chat takes about 30 seconds to restore afterward.':'Generating…'+allowance);
          if(stick)thread.scrollTop=thread.scrollHeight;
        }
        if(row.restoring)status('Answer received · Restoring normal chat…');
        if(row.checking)status('Checking the answer in a separate request…');
        if(row.reviewed){
          completed=true;
          pendingReview(null);
          const last=byId('messages').lastElementChild;
          showReview(last,row.reviewed);
          last.lastElementChild.scrollIntoView({block:'nearest'});
          status('Short review · '+(row.reviewed.elapsed||0)+' s · See the last reply');
        }
        if(row.done){
          completed=true;
          pendingReview(row.review_id);
          const stick=thread.scrollHeight-thread.clientHeight-thread.scrollTop<100;
          addCodeButtons(body);
          showReview(article,row.review);
          if(data.idle_review)queueIdle(article,row.idle_id,row.review_id);
          if(stick)thread.scrollTop=thread.scrollHeight;
          fixed.value='';
          byId('fixed-box').open=false;
          previewDigest=null;
          adaptive=false;
          verify=false;
          setLab('off');
          updateMode();
          if(repairing){
            outcomes.value='';
            resetProbes();
            repair.value='chat';
            updateMode();
          }
          const speed=row.rate?row.rate.toFixed(1)+' tokens/s · ':'';
          const selection=data.think==='auto'?'Auto → '+effort+' · ':
            data.think==='failure'?'On failure → '+effort+' · ':'';
          const used=labLabels[row.lab]?labLabels[row.lab]+' · ':'';
          const batch=row.prompt_batch;
          const dispatch=batch?'Prompt batch '+batch.limit.toLocaleString()+' · '+batch.chunks+' chunk'+(batch.chunks===1?'':'s')+' · ':'';
          const label=dispatch+used+selection+(row.thought?'Thinking used · ':effort!=='off'?'Thinking unconfirmed · ':'');
          const timing=row.draft_reused?'Confirmed draft · ':speed+row.elapsed+' s · ';
          status(label+timing+(row.cached||0).toLocaleString()+' tokens reused'+(row.done==='length'?' · Output limit reached':''));
        }
      }
    }
    if(data.op==='calculate'&&!completed)throw Error('Calculation interrupted. Your question is unchanged.');
    if(data.op==='state'&&!completed)throw Error('Chat disconnected. Reload to reconnect.');
    if((data.op==='review'||data.op==='idle_repair')&&!completed)throw Error('Review interrupted. Reload to check the last reply.');
    if(data.op==='prepare'&&!completed)throw Error('Task check interrupted. Your draft is unchanged.');
    if((data.op==='send'||data.op==='confirm')&&!completed)throw Error('Reply interrupted. Check the Jetson connection.');
  } catch(error) {
    if(follow&&!completed&&(error.name==='AbortError'||error.name==='TypeError'&&/network|fetch|load failed|terminated/i.test(error.message))){
      // Reattach to read-only state. Never replay the original POST.
      status('Connection lost · Reconnecting to chat…');
      reconnecting=true;
      setTimeout(()=>{setBusy(false);run({op:'state'});},1800);
      return;
    }
    if(article&&!completed){article.previousSibling.remove();article.remove();ask.value=draft;}
    status(error.message,true);
    return;
  } finally {
    clearInterval(wakeTimer);
    if(!reconnecting){
      setBusy(false);
      displayLab();
      if(!document.querySelector('dialog[open]'))ask.focus({preventScroll:true});
    }
  }
  if(prepared){
    const job=resumed||{...data,draft,repair:repairing};
    if(prepared.check_failed){
      const dialog=byId('check-failed');
      status('Task check incomplete. Your draft is unchanged.');
      dialog.returnValue='';
      dialog.addEventListener('close',()=>{
        if(dialog.returnValue==='continue'){
          return run({...job,op:'confirm',ticket:prepared.ticket,unchecked:true});
        }
        dismissCheck(prepared.ticket);
        status('Draft kept. Press Send to check again.');
        ask.focus({preventScroll:true});
      },{once:true});
      dialog.showModal();
      return;
    }
    if(prepared.understanding.ask===''){
      return run({...job,op:'confirm',ticket:prepared.ticket},prepared.understanding);
    }
    status('Qwen needs a clarification.');
    showTask(prepared,job);
  }
}
const repair=byId('repair'), outcomes=byId('outcomes');
const defaultHint=byId('hint').textContent;
const defaultPrompt='Ask a question or start with /calculate, /math, /algorithm, /exact-text, /constraints, /frontend, /design-critique, /ux-writing or /plain';
// Local comparisons never execute functions or send either output array.
const probes=byId('probe-panel'), comparison=byId('comparison'), usePair=byId('use-pair');
let inputs=[], pair='';
function clearPair(){
  comparison.textContent=pair='';
  usePair.hidden=true;
}
function resetProbes(){
  inputs=Array.from({length:41},(_,i)=>i);
  const kind=byId('probe-kind').value;
  if(kind!=='ints'){
    const alphabet=kind==='wider'?[-2,-1,0,1,2]:[-1,0,1];
    inputs=[];
    let level=[[]];
    for(let size=1;size<=(kind==='wider'?3:4);size++){
      level=level.flatMap(xs=>alphabet.map(x=>[...xs,x]));
      inputs.push(...level);
    }
  }
  byId('probe-values').value=JSON.stringify(inputs);
  byId('expected').value=byId('actual').value='';
  clearPair();
}
byId('small-inputs').onclick=()=>{
  if(!inputs.length)resetProbes();
  probes.showModal();
};
byId('probe-values').onclick=e=>e.target.select();
byId('probe-kind').onchange=resetProbes;
byId('expected').oninput=byId('actual').oninput=clearPair;
function integers(id){
  const text=byId(id).value;
  if(!/^\s*\[\s*-?\d+(?:\s*,\s*-?\d+)*\s*\]\s*$/.test(text))throw Error();
  const values=JSON.parse(text);
  if(!Array.isArray(values)||values.length!==inputs.length||!values.every(Number.isSafeInteger))throw Error();
  return values;
}
byId('compare').onclick=()=>{
  clearPair();
  let expected,actual;
  try{
    expected=integers('expected');
    actual=integers('actual');
  }catch{
    comparison.textContent='Each field needs a JSON array of '+inputs.length+' safe integers.';
    return;
  }
  const failed=[],passed=[];
  inputs.forEach((x,i)=>{
    const label=' input '+JSON.stringify(x)+' expected '+expected[i];
    if(expected[i]===actual[i])passed.push('PASS'+label);
    else failed.push('FAIL'+label+', got '+actual[i]);
  });
  if(!failed.length){
    comparison.textContent='All '+inputs.length+' match. Check other cases before retrying.';
    return;
  }
  pair=[failed[0],passed[0]||failed[1]].join('\n');
  comparison.textContent=failed.length+(failed.length===1?' mismatch':' mismatches')+' out of '+inputs.length+' · Review this pair\n'+pair;
  usePair.hidden=false;
};
usePair.onclick=()=>{
  if(!pair||(outcomes.value.trim()&&!confirm('Replace the existing test results with this pair?')))return;
  outcomes.value=pair;
  repair.value='tests';
  previewDigest=null;
  updateMode();
  probes.close();
  byId('response-options').close();
  outcomes.focus();
};
function updateMode(){
  const active=repair.value==='tests';
  byId('evidence').hidden=!active;
  ask.placeholder=active?'Describe the rule and paste the failing function…':defaultPrompt;
  byId('hint').textContent=checkTask
    ? defaultHint
    : verify
    ? 'Check answer adds a separate request. Include the complete problem in this turn.'
    : active
    ? 'Preview the first failure and a comparison. One request. Short · 512 may help but takes longer. Run tests yourself.'
    : byId('think').value==='failure'
      ? 'Starts fast. Paste a failing test or start a follow-up with “Bug:” for Short. Chat cannot run tests.'
      : defaultHint;
}
byId('think').onchange=()=>{defaultedShort=false;updateMode();};
repair.onchange=()=>{previewDigest=null;updateMode();};
function question(op){
  let question=ask.value;
  const active=repair.value==='tests';
  if(/^\s*\/calculate(?:\s|$)/i.test(question)){
    const text=question.replace(/^\s*\/calculate\s*/i,'');
    if(!text)return status('Add a complete question after /calculate.',true);
    if(active||lab!=='off'||resident||adaptive||pendingTask||fixed.value.trim()){
      return status('Use ordinary chat with a standalone question and empty Fixed input.',true);
    }
    if(op==='preview'){
      inspect('Calculator preview',text);
      offerCalculation(text);
      return;
    }
    return run({op:'calculate',question:text});
  }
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
  if(checkTask&&op==='send')op='prepare';
  return run({op,question,draft_ahead:draftWhileAsking(),check_task:checkTask,fixed:checkTask?fixed.value:'',draft:ask.value,repair:active,mode:byId('mode').value,think:byId('think').value,lab,verify,adaptive,preview:previewDigest});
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
byId('about').onclick=()=>byId('about-panel').showModal();
const clearDocument=window.setupDocuments?.({key,clearIdle,status,canOpen:()=>!busy&&!pendingTask&&!!key});
byId('reset').onclick=()=>{clearDocument?.();run({op:'reset'});};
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
enableTask(true);
updateMode();
if(key)run({op:'state'});
else {
  byId('privacy').textContent='Open the full private link from the launcher to start chatting.';
  for(const item of controls)item.disabled=true;
}
