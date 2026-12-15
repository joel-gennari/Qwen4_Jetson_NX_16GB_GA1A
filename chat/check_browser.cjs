// Run in chat with Playwright available. Only a temporary synthetic project is used.
const {chromium}=require('playwright');
const plain=process.argv.includes('--plain');
const lan=process.argv.includes('--lan');
if(lan && process.argv.includes('--live'))throw Error('Use the loopback HTTPS check with mocks only.');
const live=process.argv.includes('--live');
const trial=process.argv.includes('--trial');
const background=process.argv.includes('--background');
if(background&&(!plain||live||lan))throw Error('Use --background with the plain loopback fixture only.');
const experiment=process.argv.find(a=>a.startsWith('--lab='))?.slice(6);
if(experiment!==undefined&&(!live||!plain||!['direct','loop','k16','k16_alpha'].includes(experiment))){
  throw Error('Experimental smoke checks require --live --plain and a single supported --lab= mode.');
}
const child=require('child_process').spawn('python3',['-B','-u','-c',`
import tempfile,os,pathlib,server,test_server,socket,lan,io,json
def mock_task(path,data):
    if path!='tokenize' and data.get('max_tokens')==384:
        row=dict(choices=[dict(delta=dict(content='def area(w, h): return w*h'),finish_reason='stop')])
        return io.BytesIO(b'data: '+json.dumps(row).encode()+bytes([10]))
    if path!='tokenize' and data.get('reasoning_budget_tokens')==256:
        question='Gross or net?' if 'UNCLEAR' in data['messages'][-1]['content'] else 'NONE'
        if question!='NONE' and 'choose' in data['messages'][-1]['content'] and '| Assume:' in data['messages'][-1]['content']:
            question+=' | Assume: Use <b>net</b> receipts.'
        shared=' | Shared: area.py' if 'area.py' in data['messages'][-1]['content'] else ''
        delta=dict(content=chr(10).join(['Task: Check <b>fees</b>', 'Plan: Compare amounts.'+shared, 'Ask: '+question]),
                   reasoning_content='hidden test string')
        if 'BROKEN CHECK' in data['messages'][-1]['content']:
            delta['content']='Unusable check'
        row=dict(choices=[dict(delta=delta,finish_reason='stop')])
        return io.BytesIO(b'data: '+json.dumps(row).encode()+bytes([10]))
    if path!='tokenize' and 'RELOAD MID REPLY' in data['messages'][-1]['content']:
        import time,contextlib
        @contextlib.contextmanager
        def slow():
            def chunks():
                for i,text in enumerate(('First',' part',' and',' last')):
                    if i: time.sleep(0.8)
                    choice=dict(delta=dict(content=text,reasoning_content='private'),finish_reason='stop' if i==3 else None)
                    yield b'data: '+json.dumps(dict(choices=[choice])).encode()+bytes([10])
            yield chunks()
        return slow()
    if path!='tokenize' and 'assert fee(3) == 7' in data['messages'][-1]['content']:
        content='def fee(n): return n * 2'
        if 'Local review evidence' in data['messages'][-1]['content'] or 'Revisit the original task' in data['messages'][-1]['content']:
            content+=' + 1'
        row=dict(choices=[dict(delta=dict(content=content,reasoning_content='private'),finish_reason='stop')])
        return io.BytesIO(b'data: '+json.dumps(row).encode()+bytes([10]))
    if path!='tokenize' and 'Check membership' in data['messages'][-1]['content']:
        row=dict(choices=[dict(delta=dict(content='const ok = age => age > 18;',reasoning_content='private'),finish_reason='stop')])
        return io.BytesIO(b'data: '+json.dumps(row).encode()+bytes([10]))
    return test_server.mock_model(path,data)
with tempfile.TemporaryDirectory() as td:
    home=pathlib.Path(td).resolve()
    os.environ['HOME']=str(home)
    os.environ['QWEN4_EXPERIMENTAL_LOW']='${trial?'1':'0'}'
    os.environ['QWEN4_EXPERIMENTAL_AUTO']='${trial?'1':'0'}'
    os.environ['QWEN4_EXPERIMENTAL_LAB']='${experiment?'1':'0'}'
    root=${plain?'None':'test_server.fixture(home)'}
    ${live?'':'server.post=mock_task; server.capacity=lambda:32768'}
    if ${live?'False':'True'}:
        server.computation.boost_full=lambda client,text: json.dumps(dict(op='calc',expr='9+4'))
        import review_transport,json
        if root:
            with (root/'inventory.py').open('a') as out:
                print('# Never return negative stock.', file=out)
        def review(self,prompt):
            if 'PROJECT SCAN' in prompt:
                return json.dumps(dict(concerns=['Check small stock']))
            if 'PROJECT PROBE' in prompt:
                return json.dumps(dict(probes=[dict(id=1,rule='Never return negative stock.',
                    quote='return stock - 17',case='stock=0',expected='0',predicted='-17')]))
            if 'PROJECT EXPLAIN' in prompt:
                return json.dumps(dict(details=[dict(id=1,why='Negative availability <b>shown</b>',
                    check='Try stock 0 and 17.',limits='Check the caller.')]))
            if 'STAGE: VERIFY' in prompt and 'Read-only project review' in prompt:
                return json.dumps(dict(findings=[dict(id=1,title='Negative reserve',suggestion='Clamp at zero.')]))
            if 'STAGE: SCAN' in prompt:
                return json.dumps(dict(concerns=['Check age 18']))
            if 'STAGE: PROBE' in prompt:
                if 'Check membership' not in prompt:
                    return json.dumps(dict(probes=[]))
                return json.dumps(dict(probes=[dict(id=1,rule='Include age 18',quote='18',case='age 18',expected='accepted',predicted='excluded')]))
            return json.dumps(dict(findings=[dict(id=1,title='Excluded boundary',suggestion='Use >= 18')]))
        review_transport.Request.infer=review
    def power_status():
        return dict(mode='MAXN',ceiling='918 MHz',thermal='Junction 48.2 °C',modes=['MAXN · 918 MHz','25W · 408 MHz'],
                    same_mask=['MAXN','25W'],notes=['Super is absent from the active power table.'])
    with server.serve(root,power_reader=power_status) as http:
        http.chat.background=${background?'True':'False'}
        try:
            if ${lan?'True':'False'}:
                with socket.socket() as sock:
                    sock.bind(('127.0.0.1',0))
                    port=sock.getsockname()[1]
                with lan.gateway(http,'127.0.0.1',port) as (proxy,_,__):
                    print(http.origin+'/#'+http.key,flush=True)
                    proxy.wait()
            else:
                print(http.origin+'/#'+http.key,flush=True)
                http.serve_forever()
        except KeyboardInterrupt: pass
`],{cwd:__dirname,stdio:['ignore','pipe','inherit']});
let browser;
(async()=>{
  const url=await new Promise((resolve,reject)=>{
    child.stdout.once('data',data=>resolve(String(data).trim()));
    child.once('exit',()=>reject(Error('Fixture closed')));
  });
  browser=await chromium.launch({headless:true,channel:'chrome'});
  // The disposable CA is verified in test_lan.py. Never install it in the browser.
  const page=await browser.newPage({ignoreHTTPSErrors:lan,viewport:{width:1150,height:760}});
  page.setDefaultTimeout(9000);
  page.on('dialog',d=>d.accept());
  const check=(ok,label)=>{if(!ok)throw Error(label);};
  const skipTask=async tab=>{
    await tab.waitForSelector('#task-switch[aria-checked="true"]:enabled');
    await tab.click('#task-switch');
    check(await tab.getAttribute('#check-task','aria-checked')==='false'&&await tab.isHidden('#fixed-box'),'Task controls out of sync');
  };
  if(!live){
    if(plain&&!lan&&!background){
      const startup=await browser.newPage();
      startup.setDefaultTimeout(5000);
      const posts=[],errors=[];
      startup.on('pageerror',e=>errors.push(e.message));
      startup.on('request',req=>{if(req.method()==='POST')posts.push(req);});
      await startup.route('**/app.js',route=>route.abort());
      await startup.goto(url);
      check(await startup.isDisabled('#send')&&await startup.isDisabled('#remember button'),'Forms enabled without chat code');
      await startup.fill('#ask','Unsent draft');
      await startup.evaluate(()=>{
        document.querySelector('#note').value='Unsent note';
        for(const id of ['question','remember'])document.getElementById(id).requestSubmit();
      });
      check(!posts.length&&startup.url()===url,'Native form submission left chat');
      await startup.unroute('**/app.js');
      await startup.route('**/folders.js',route=>route.fulfill({status:404}));
      await startup.reload();
      await startup.waitForSelector('#send:enabled');
      check(await startup.isVisible('#startup-warning')&&await startup.isVisible('#task-switch'),
        'Missing folder script disabled current chat');
      await startup.fill('#ask','Keep my draft');
      await startup.click('#folder-toggle');
      await startup.locator('#inspect[open]').filter({hasText:'reopen chat'}).waitFor();
      await startup.click('#inspect button');
      check(await startup.inputValue('#ask')==='Keep my draft','Folder notice lost the draft');
      await startup.click('#preview');
      await startup.locator('#inspect[open]').filter({hasText:'Keep my draft'}).waitFor();
      // Before browser assets were pinned, old helpers could serve the new page without folders.js.
      const oldState={name:'Chat',project:false,turns:1,transcript:[['Previous','Earlier answer']],notes:[]};
      await startup.route('**/api',route=>{
        const job=route.request().postDataJSON();
        const rows=job.op==='state'?[oldState]:[{tokens:20,capacity:32768},{delta:'New answer'},{done:'stop',elapsed:1}];
        return route.fulfill({body:rows.map(row=>JSON.stringify(row)+'\n').join('')});
      });
      await startup.reload();
      await startup.locator('#messages').filter({hasText:'Earlier answer'}).waitFor();
      check(await startup.isHidden('#task-switch')&&await startup.isVisible('#startup-warning'),'Missing old helper notice');
      await startup.fill('#ask','Follow up');
      await startup.click('#send');
      await startup.locator('#messages').filter({hasText:'New answer'}).waitFor();
      check(!errors.length&&posts.map(req=>req.postDataJSON().op).join(',')==='state,preview,state,send'&&
        posts.every(req=>!req.isNavigationRequest()&&req.headers()['x-session']===new URL(url).hash.slice(1)),
        'Unexpected request or browser error during startup recovery');
      await startup.close();
    }
    // Never switch the actual model during browser tests. Use a separate synthetic tab.
    const lab=await browser.newPage({ignoreHTTPSErrors:lan,hasTouch:true});
    lab.setDefaultTimeout(6000);
    await lab.setViewportSize({width:320,height:660});
    const requests=[];
    // Hand-written, isolated HTML. Never run a model answer in this fixture.
    const cdn='https://unpkg.com/three@0.160.0/';
    const imports=['build/three.module.js','examples/jsm/controls/OrbitControls.js'];
    const loaded=[];
    await lab.route('https://unpkg.com/**',route=>{
      const path=route.request().url().slice(cdn.length);
      loaded.push(path);
      return route.fulfill({contentType:'text/javascript',headers:{'Access-Control-Allow-Origin':'*'},
        body:imports.includes(path)?'export const ready=true;':''});
    });
    const html='<!DOCTYPE html>\n  <b>'+'waves '.repeat(50)+'</b>\n'+
      '<script type="importmap">{"imports":{"three":"'+cdn+imports[0]+'","three/addons/":"'+cdn+'examples/jsm/"}}</script>\n'+
      '<script type="module">import * as a from "three"; import * as b from "three/addons/controls/OrbitControls.js";'+
      'if(a.ready && b.ready && self.origin==="null")document.body.innerText="Modules loaded";</script>\n';
    const script='const tide = 1;\n';
    const blocks='Example reply\n```html\n'+html+'```\nMore text\n```js\n'+script+'```\nEnd';
    const unfinished='<!doctype html><style>body{background:black}</style>\n'+
      '<script src="'+cdn+imports[0]+'"></script><script type="module">const point = new';
    let restoreBlocks=false,restoreCutoff=false;
    let available=false, interrupt=false, resident=false, batchAvailable=false;
    await lab.route('**/api',async route=>{
      const job=route.request().postDataJSON();
      requests.push(job);
      if(job.op==='prepare')return route.fulfill({body:'{"error":"Unknown action"}\n'});
      const state={name:'Experiment fixture',project:false,lab_available:available,resident,batch_available:batchAvailable,notes:[],turns:0};
      if(restoreBlocks)Object.assign(state,{turns:1,transcript:[['Demo',blocks]]});
      if(restoreCutoff)Object.assign(state,{turns:3,transcript:[
        ['First','```html\n'+unfinished],['Fenced','```html\n'+unfinished+'\n```'],['Second',blocks]]});
      const context={lab:job.lab,adaptive:job.adaptive,verify:job.verify,check_task:job.check_task,digest:'test',effort:job.think,budget:job.think==='short'?512:0,
        files:[],bytes:40,notes:''};
      const events=job.op==='review'?[{checking:true},{reviewed:{status:'same',short:true,elapsed:2}}]:job.op==='send'||job.op==='preview'?[{context}]:[state];
      if(job.op==='send'){
        events.push({tokens:12,capacity:4096},{delta:job.verify?blocks:'Example reply'});
        if(job.verify)events.push({checking:true});
        const review=job.verify?{status:'different',suggestion:'Try <b>this</b>\n```\nnew text\n```',elapsed:2}:null;
        const prompt_batch=job.adaptive?{limit:128,chunks:3,peak:128}:null;
        if(!interrupt)events.push({done:'stop',prompt_batch,review_id:job.verify?null:'sample-id',lab:job.lab,elapsed:1,thought:job.think==='short',review});
      }
      await route.fulfill({contentType:'application/x-ndjson',body:events.map(x=>JSON.stringify(x)+'\n').join('')});
    });
    const openOptions=async()=>{
      await lab.click('#options');
      await lab.waitForSelector('#response-options[open]');
    };
    const done=()=>lab.getByRole('button',{name:'Done',exact:true}).click();
    const enabled=id=>lab.getAttribute('#'+id,'aria-checked').then(v=>v==='true');
    await lab.goto(url);
    await lab.fill('#ask','Keep this draft.');
    const beforeTask=requests.length;
    await lab.tap('#task-about');
    check(await enabled('task-switch')&&await enabled('check-task')&&await lab.isVisible('#task-tip')&&
      await lab.locator('#task-tip').evaluate(el=>{
        const r=el.getBoundingClientRect();
        return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight&&el.scrollWidth<=el.clientWidth&&
          el.innerText.includes('conflict')&&el.innerText.includes('automatically')&&el.innerText.includes('cached');
      }),'Check task default or mobile help');
    await lab.keyboard.press('Escape');
    check(await lab.isHidden('#task-tip')&&await lab.inputValue('#ask')==='Keep this draft.'&&requests.length===beforeTask,'Task help side effects');
    check(await lab.textContent('#send')==='Send ↑','Task switch replaced Send');
    await lab.press('#ask','Enter');
    await lab.locator('#status').filter({hasText:'reopen chat'}).waitFor();
    check(await lab.inputValue('#ask')==='Keep this draft.'&&requests.length===beforeTask+1&&
      requests.at(-1).op==='prepare','Old helper lost the draft or retried');
    await skipTask(lab);
    check(await lab.textContent('#send')==='Send ↑','Send label changed with Check task off');
    const repairAbout=lab.getByRole('button',{name:'About Chat and Test repair'});
    const repairTip=lab.locator('#repair-tip');
    await lab.fill('#ask','Keep this draft.');
    const beforeHelp=requests.length;
    await repairAbout.tap();
    check(await repairTip.isVisible()&&await repairAbout.getAttribute('aria-expanded')==='true'&&
      await repairTip.evaluate(el=>{
        const box=el.getBoundingClientRect();
        return box.left>=0&&box.right<=innerWidth&&box.top>=0&&box.bottom<=innerHeight&&
          el.scrollWidth<=el.clientWidth&&el.innerText.includes('FAIL pages(4)')&&el.innerText.includes('PASS pages(0)');
      }),'Missing or clipped mobile repair help');
    await lab.tap('.brand');
    check(await repairTip.isHidden()&&await lab.inputValue('#repair')==='chat'&&
      await lab.inputValue('#ask')==='Keep this draft.'&&requests.length===beforeHelp,'Help changed the draft or sent a request');
    await lab.tap('#direct-about');
    check(await lab.isDisabled('#direct-switch')&&await lab.isVisible('#direct-setup'),'Missing lab launch help');
    await lab.tap('.brand');
    check(await lab.isHidden('#direct-tip'),'Outside tap did not dismiss help');
    await openOptions();
    check(await lab.isVisible('#lab-unavailable')&&await lab.isDisabled('#direct')&&await lab.isDisabled('#loop')&&
      await lab.isDisabled('#experts')&&await lab.isDisabled('#adaptive')&&await lab.isDisabled('#calibrate'),'Unsupported switches active');
    const options=lab.locator('#response-options');
    const results=[['verify','No code'],['verify-short','481'],['adaptive','129–512'],['direct','12/12'],['loop','5/12'],['experts','8/12'],['calibrate','6/12']];
    for(const [id,score] of results){
      const help=options.locator('[aria-controls="'+id+'-results"]');
      await help.tap();
      const result=options.locator('#'+id+'-results');
      check(await result.isVisible()&&(await result.textContent()).includes(score)&&
        await result.evaluate(el=>{
          const box=el.getBoundingClientRect(), panel=el.closest('dialog').getBoundingClientRect();
          return box.top>=panel.top&&box.bottom<=panel.bottom&&el.scrollWidth<=el.clientWidth;
        }),'Missing or clipped results for '+id);
      await lab.keyboard.press('Escape');
      check(await result.isHidden()&&await options.isVisible()&&!await enabled(id),'Help changed '+id+' or closed Options');
    }
    check(requests.length===beforeHelp&&await lab.inputValue('#ask')==='Keep this draft.','Results changed the draft or sent a request');
    check(await lab.isDisabled('#verify-short'),'Unprompted review budget');
    await lab.tap('#verify');
    await lab.tap('#verify-short');
    await done();
    check(await enabled('verify')&&(await lab.textContent('#options-summary')).includes('Short check'),'Check selection');
    await lab.click('#preview');
    await lab.waitForSelector('#inspect[open]');
    check((await lab.textContent('#source')).includes('One extra request'),'Preview omitted independent check');
    await lab.click('#inspect button');
    await lab.click('#send');
    await lab.locator('.second-opinion').waitFor();
    check(requests.at(-1).verify==='short'&&!await enabled('verify')&&await lab.isDisabled('#verify-short')&&
      (await lab.textContent('.second-opinion')).includes('Try <b>this</b>')&&
      await lab.locator('.second-opinion b').count()===0&&
      (await lab.textContent('#messages')).includes('Example reply'),'Check changed reply, rendered markup or stayed on');
    check(requests.filter(job=>job.op==='send').length===1,'Check preview generated a request');
    const copies=lab.getByRole('button',{name:'Copy code'});
    check(await copies.count()===3&&!await lab.locator('.answer b').count(),'Missing copy action or rendered code');
    // Keep test strings off the system clipboard.
    await lab.evaluate(()=>Object.defineProperty(navigator,'clipboard',{value:{
      writeText:async text=>{window.copied=text;}
    }}));
    for(const [i,code] of [html,script,'new text\n'].entries()){
      await copies.nth(i).click();
      check(await lab.evaluate(()=>window.copied)===code,'Copied the wrong code or surrounding prose');
    }
    check(await lab.locator('.code-actions').filter({hasText:'Copied'}).count()===3&&
      await lab.evaluate(()=>document.querySelector('#thread').scrollWidth<=document.querySelector('#thread').clientWidth),
      'Missing copy feedback or mobile overflow');
    restoreBlocks=true;
    await lab.reload();
    await copies.first().waitFor();
    restoreBlocks=false;
    await lab.evaluate(()=>Object.defineProperty(navigator,'clipboard',{value:undefined}));
    await copies.first().click();
    await lab.locator('.code-actions').filter({hasText:'Text selected'}).waitFor();
    // Chrome omits the final line break from the rendered selection string.
    check(await lab.evaluate(()=>getSelection().getRangeAt(0).toString())===html,'Clipboard fallback lost restored code');
    const runHtml=lab.getByRole('button',{name:'Show preview'});
    check(await runHtml.count()===1&&!await lab.locator('iframe').count()&&!loaded.length,'Unexpected preview');
    await runHtml.click();
    const permission=lab.locator('#html-permission');
    check(await permission.isVisible()&&await lab.textContent('#html-sites')==='unpkg.com','Wrong preview permission');
    await permission.getByText('Cancel').click();
    check(!await lab.locator('iframe').count()&&!loaded.length,'Preview started without approval');
    await runHtml.click();
    await permission.getByText('Allow once').click();
    const htmlPreview=lab.frameLocator('#html-frame iframe');
    await htmlPreview.getByText('Modules loaded').waitFor();
    check(loaded.length===2&&imports.every(path=>loaded.includes(path))&&await lab.isHidden('main')&&
      await lab.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Preview imports or phone layout');
    await lab.setViewportSize({width:1150,height:760});
    await lab.click('#restart-html');
    await htmlPreview.getByText('Modules loaded').waitFor();
    check(await lab.isVisible('main')&&await lab.isVisible('#html-preview')&&loaded.length===4,'Side panel restart');
    await lab.click('#close-html');
    check(!await lab.locator('iframe').count()&&await runHtml.evaluate(el=>el===document.activeElement),'Preview cleanup');
    await runHtml.click();
    await permission.waitFor();
    await lab.keyboard.press('Escape');
    await permission.waitFor({state:'hidden'});
    check(!await lab.locator('iframe').count(),'Approval persisted after closing preview');
    const local='<!doctype html><p>Local sample</p><script src="https://unpkg.com/other.js"></script>';
    await lab.locator('pre.html-code').evaluate((pre,text)=>{pre.textContent=text;},local);
    await runHtml.click();
    await htmlPreview.getByText('Local sample').waitFor();
    await lab.locator('#html-status').filter({hasText:'Resource blocked'}).waitFor();
    check(loaded.length===4,'Unapproved resource requested');
    await lab.click('#close-html');
    // An older, cut-off answer no longer has the latest turn's cutoff flag.
    restoreCutoff=true;
    await lab.reload();
    const warnings=lab.getByText('Preview unavailable · Incomplete HTML');
    await warnings.first().waitFor();
    const partial=lab.locator('.answer').first();
    check(await warnings.count()===2&&await partial.locator('pre').textContent()===unfinished&&
      await partial.getByText('Copy code').count()===1&&
      !await partial.locator('.run-html').count()&&await runHtml.count()===1&&
      !await lab.locator('iframe').count()&&loaded.length===4,'Incomplete preview or missing later preview');
    await runHtml.click();
    await permission.getByText('Cancel').click();
    restoreCutoff=false;
    await lab.setViewportSize({width:320,height:660});
    requests.length=0;
    available=true;
    await lab.reload();
    await skipTask(lab);
    await lab.fill('#ask','Review this function.');
    await lab.selectOption('#think','short');
    await lab.hover('#direct-about');
    const tip=lab.locator('#direct-tip');
    check(await tip.isVisible()&&await lab.isHidden('#direct-setup')&&
      (await tip.textContent()).includes('71%')&&await tip.evaluate(el=>{
        const box=el.getBoundingClientRect();
        return box.left>=0&&box.right<=innerWidth&&box.top>=0;
      }),'Missing or clipped direct help');
    await lab.hover('.brand');
    check(!await tip.isVisible(),'Hover help remained open');
    await lab.focus('#direct-about');
    check(await tip.isVisible(),'Missing keyboard help');
    await lab.keyboard.press('Escape');
    check(!await tip.isVisible()&&!await enabled('direct-switch'),'Escape or default state');
    await lab.tap('#direct-switch');
    check(await enabled('direct')&&await lab.isVisible('#direct-cost'),'Shortcut did not select direct mode');
    await openOptions();
    check(!await lab.isVisible('#lab-unavailable')&&await lab.isDisabled('#calibrate'),'Calibration dependency');
    check(!await enabled('loop')&&!await enabled('experts')&&!await enabled('calibrate'),'Lab default');
    await options.getByRole('button',{name:'Direct decoding results'}).hover();
    await options.getByRole('button',{name:'Looping results'}).hover();
    check(await lab.isHidden('#direct-results')&&await lab.isVisible('#loop-results')&&await enabled('direct'),
      'Hovering another result changed the selection or blocked help');
    await lab.keyboard.press('Escape');
    await lab.locator('#response-options').getByRole('switch',{name:'Direct decoding'}).click();
    check(!await enabled('direct-switch')&&await lab.isHidden('#direct-cost'),'Shortcut stayed active');
    await lab.click('#direct');
    check(await enabled('direct')&&!await enabled('loop')&&!await enabled('experts'),'Direct absent');
    await lab.getByRole('switch',{name:'Looping'}).click();
    check(!await enabled('direct')&&!await enabled('direct-switch'),'Direct not cleared');
    check(await enabled('loop')&&!await enabled('experts'),'Looping absent');
    await done();
    await lab.click('#preview');
    await lab.waitForSelector('#inspect[open]');
    const preview=await lab.textContent('#source');
    check(preview.includes('Looping')&&preview.includes('512')&&preview.includes('4K')&&
      requests.at(-1).lab==='loop'&&requests.at(-1).op==='preview','Loop preview');
    await lab.click('#inspect button');
    await openOptions();
    await lab.getByRole('switch',{name:'More experts'}).click();
    check(!await enabled('loop')&&await enabled('experts')&&!await enabled('calibrate'),'Mutual exclusion');
    await done();
    await lab.click('#preview');
    await lab.waitForSelector('#inspect[open]');
    check(requests.at(-1).lab==='k16','Plain 16 preview');
    await lab.click('#inspect button');
    await openOptions();
    await lab.getByRole('switch',{name:'Token calibration'}).click();
    check(await enabled('experts')&&await enabled('calibrate'),'Missing calibration');
    check(await lab.locator('#response-options').evaluate(el=>el.scrollWidth<=el.clientWidth),'Options overflow');
    await done();
    check(await lab.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Mobile summary overflow');
    check(!requests.some(job=>job.op==='send'),'Preview generated a request');
    interrupt=true;
    await lab.click('#send');
    await lab.locator('#status').filter({hasText:'interrupted'}).waitFor();
    check(requests.at(-1).preview==='test','Trial change discarded the reviewed preview');
    check((await lab.inputValue('#ask'))==='Review this function.'&&
      requests.filter(job=>job.op==='send').length===1,'Interrupted request retried or lost draft');
    interrupt=false;
    await lab.click('#send');
    await lab.locator('#status').filter({hasText:'tokens reused'}).waitFor();
    check(requests.at(-1).lab==='k16_alpha'&&requests.at(-1).think==='short','Calibrated send');
    check(!await lab.isVisible('#options-summary')&&await lab.inputValue('#think')==='short','One-turn reset');
    await lab.setViewportSize({width:1150,height:760});
    await repairAbout.hover();
    check(await repairTip.isVisible(),'Missing repair hover help');
    await lab.hover('.brand');
    check(await repairTip.isHidden(),'Repair hover help remained open');
    await lab.focus('#repair');
    await lab.keyboard.press('Tab');
    check(await repairTip.isVisible(),'Missing keyboard repair help');
    await lab.keyboard.press('Escape');
    check(await repairTip.isHidden()&&await repairAbout.getAttribute('aria-expanded')==='false','Escape did not dismiss repair help');
    await lab.fill('#ask','Check this repair.');
    await lab.click('#direct-switch');
    await lab.click('#preview');
    await lab.waitForSelector('#inspect[open]');
    check((await lab.textContent('#source')).includes('Direct decoding')&&requests.at(-1).lab==='direct',
      'Shortcut preview');
    await lab.click('#inspect button');
    await lab.click('#send');
    await lab.locator('#status').filter({hasText:'Direct decoding · Thinking used'}).waitFor();
    check(requests.at(-1).lab==='direct'&&requests.at(-1).think==='short'&&!await enabled('direct-switch')&&
      !await enabled('direct')&&await lab.isHidden('#direct-cost')&&await lab.inputValue('#think')==='short',
      'Direct send or one-turn reset');
    await openOptions();
    check(await lab.isDisabled('#calibrate')&&!await enabled('experts'),'Stale calibration');
    await lab.click('#experts');
    await lab.click('#calibrate');
    await lab.click('#loop');
    check(!await enabled('experts')&&!await enabled('calibrate')&&await lab.isDisabled('#calibrate'),
      'Looping retained expert settings');
    await done();
    await lab.click('#reset');
    await lab.waitForSelector('#options-summary',{state:'hidden'});
    await skipTask(lab);
    const before=requests.length;
    await openOptions();
    await lab.click('#small-inputs');
    const ints=JSON.parse(await lab.inputValue('#probe-values'));
    check(ints.length===41&&ints.every((x,i)=>x===i),'Integer probes');
    await lab.fill('#expected',JSON.stringify(ints));
    await lab.fill('#actual','[1,2]');
    await lab.click('#compare');
    check(await lab.isHidden('#use-pair'),'Accepted truncated outputs');
    await lab.fill('#actual',JSON.stringify(ints));
    await lab.click('#compare');
    check((await lab.textContent('#comparison')).includes('All 41')&&await lab.isHidden('#use-pair'),'False mismatch');
    await lab.selectOption('#probe-kind','wider');
    const wider=JSON.parse(await lab.inputValue('#probe-values'));
    check(wider.length===155&&new Set(wider.map(x=>JSON.stringify(x))).size===155&&
      wider.every(x=>x.length>=1&&x.length<=3&&x.every(n=>[-2,-1,0,1,2].includes(n)))&&
      wider.some(x=>JSON.stringify(x)==='[1,2]'),'Mixed magnitudes');
    await lab.selectOption('#probe-kind','lists');
    const lists=JSON.parse(await lab.inputValue('#probe-values'));
    check(lists.length===120&&new Set(lists.map(x=>JSON.stringify(x))).size===120&&
      lists.every(x=>x.length>=1&&x.length<=4&&x.every(n=>[-1,0,1].includes(n))),'List probes');
    check(!await lab.inputValue('#expected'),'Stale results');
    const values=lists.map(xs=>xs.length);
    await lab.fill('#expected',JSON.stringify(values));
    values[1]=9;
    await lab.fill('#actual',JSON.stringify(values));
    await lab.click('#compare');
    check(await lab.locator('#probe-panel').evaluate(el=>el.scrollWidth<=el.clientWidth),'Probe overflow');
    await lab.click('#use-pair');
    check((await lab.inputValue('#outcomes'))==='FAIL input [0] expected 1, got 9\nPASS input [-1] expected 1'&&
      (await lab.inputValue('#repair'))==='tests'&&requests.length===before,'Local test review');
    await lab.selectOption('#repair','chat');
    await lab.fill('#ask','Regular request');
    await lab.click('#send');
    await lab.locator('#status').filter({hasText:'tokens reused'}).waitFor();
    check(requests.at(-1).lab==='off','New chat retained trial');
    await lab.fill('#ask','Draft survives the last check.');
    await openOptions();
    await lab.tap('[aria-controls=last-results]');
    check(await lab.isVisible('#last-results'),'Last reply help');
    await lab.keyboard.press('Escape');
    await lab.click('#review-last');
    await lab.locator('#status').filter({hasText:'Short review'}).waitFor();
    check(requests.at(-1).op==='review'&&requests.at(-1).review_id==='sample-id'&&
      Object.keys(requests.at(-1)).length===2&&await lab.isHidden('#last-check')&&
      await lab.inputValue('#ask')==='Draft survives the last check.'&&
      (await lab.textContent('#messages')).includes('repeated'),'Last review contents or state');
    resident=true;
    available=false;
    await lab.reload();
    await skipTask(lab);
    await lab.fill('#ask','Resident check.');
    await lab.click('#direct-switch');
    check((await lab.textContent('#direct-cost')).includes('32K'),'Resident cost');
    check((await lab.textContent('#direct-result')).includes('3/6')&&
      (await lab.textContent('#direct-results')).includes('19/30'),'Missing resident results');
    await openOptions();
    check(await enabled('direct')&&await lab.isDisabled('#experts')&&await lab.isDisabled('#loop'),
      'Resident allowed an isolated switch');
    await done();
    await lab.click('#preview');
    await lab.waitForSelector('#inspect[open]');
    check((await lab.textContent('#source')).includes('32K'),'Incorrect resident preview');
    await lab.click('#inspect button');
    await lab.click('#send');
    await lab.locator('#status').filter({hasText:'tokens reused'}).waitFor();
    check(requests.at(-1).lab==='direct'&&!await enabled('direct-switch'),'Resident direct did not reset');
    check(await lab.isDisabled('#adaptive'),'Unqualified resident server allowed batching');
    batchAvailable=true;
    await lab.reload();
    await lab.waitForSelector('#task-switch[aria-checked="true"]:enabled');
    await lab.fill('#ask','Check the rule.');
    const checkDrafting=async expected=>{
      await lab.click('#preview');
      await lab.waitForSelector('#inspect[open]');
      const job=requests.at(-1);
      check(job.op==='preview'&&job.check_task&&job.draft_ahead===expected,'Incorrect draft mode');
      await lab.click('#inspect button');
    };
    await checkDrafting(true);
    await lab.tap('#direct-switch');
    await checkDrafting(false);
    await lab.tap('#direct-switch');
    await openOptions();
    await lab.tap('#adaptive');
    await done();
    await checkDrafting(false);
    await openOptions();
    await lab.tap('#adaptive');
    await done();
    await checkDrafting(true);
    await skipTask(lab);
    await lab.fill('#ask','Change the function.');
    await lab.selectOption('#think','short');
    await openOptions();
    await lab.tap('#adaptive');
    await lab.tap('#direct');
    check(await enabled('adaptive')&&await enabled('direct'),'Prompt control conflicts with Direct');
    await done();
    check((await lab.textContent('#options-summary')).includes('Adaptive batch'),'Missing prompt option');
    await lab.click('#preview');
    await lab.waitForSelector('#inspect[open]');
    check((await lab.textContent('#source')).includes('129–512')&&requests.at(-1).op==='preview',
      'Incorrect prompt batch preview');
    await lab.click('#inspect button');
    await lab.click('#send');
    await lab.locator('#status').filter({hasText:'Prompt batch 128'}).waitFor();
    check(requests.at(-1).adaptive&&requests.at(-1).think==='short'&&requests.at(-1).lab==='direct'&&
      !await enabled('adaptive')&&!await enabled('direct')&&
      (await lab.textContent('#status')).includes('3 chunks'),'Adaptive send, dispatch or reset failed');
    await openOptions();
    await lab.tap('#adaptive');
    await done();
    await lab.click('#reset');
    await lab.waitForSelector('#intro');
    check(!await enabled('adaptive')&&await lab.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),
      'Adaptive reset or mobile layout');
    await lab.close();
  }
  const send=async()=>{
    await page.click('#send');
    await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('tokens reused')||
      document.querySelector('.error'),null,{timeout:experiment?780000:120000});
    check(!await page.locator('.error').count(),'Reply failed');
    return page.textContent('.answer');
  };
  await page.goto(url);
  await page.setViewportSize({width:375,height:740});
  if(!live){
    if(plain&&!background)await require('./check_folders.cjs')(page,check);
    check(await page.inputValue('#think')==='short'&&await page.isVisible('#fixed-box'),'Task check should start on Short');
    for(const [prompt,label] of [['Review this dashboard','Design critique · Automatic'],
      ['/auto-design Review this dashboard','Choose design workflow · On send'],
      ['Write a function that calculates the mean of two numbers.','Algorithmic reasoning · Automatic'],
      ['Calculate the median of 9, 4 and 6',''],
      ['/math Compare the two ratios','Mathematical reasoning · Manual'],
      ['/algorithm Find the best arrangement','Algorithmic reasoning · Manual'],
      ['/exact-text Reverse this string','Exact text processing · Manual'],
      ['/constraints Write two lines','Output constraints · Manual'],
      ['/plain Calculate the median of 9, 4 and 6',''],
      ['/ux-writing Review this dashboard','Interface wording · Manual'],['/plain Review this dashboard','']]){
      await page.fill('#ask',prompt);
      await page.click('#preview');
      await page.waitForSelector('#inspect[open]');
      const preview=await page.textContent('#source');
      check(preview.includes(prompt)&&preview.includes(label)&&
        (preview.includes('GA1A specialist guidance')||preview.includes('omit backticks'))===!!label,'Wrong specialist preview');
      await page.click('#inspect button');
    }
    const originalMode=await page.inputValue('#mode');
    if(!plain)await page.selectOption('#mode','off');
    for(const [prefix,trigger] of [['','#preview'],['/calculate ','#send']]){
      const task=prefix+'Calculate 9 plus 4.';
      await page.fill('#ask',task);
      await page.click(trigger);
      if(!prefix)await page.click('#calculate');
      await page.locator('#inspect[open]').filter({hasText:'Tool-assisted result'}).waitFor();
      check((await page.textContent('#source')).startsWith('13')&&await page.inputValue('#ask')===task,
        'Calculation must preserve question and show result');
      await page.click('#inspect button');
    }
    const schedule='/calculate One machine runs one job at a time, without preemption. '+
      'When free, take the shortest available job, breaking ties by alphabetically earliest name. '+
      'Jobs are (name, arrival minute, duration): (A,0,7), (B,2,3), (C,4,2). '+
      'Give completion minutes in alphabetical job order.';
    await page.fill('#ask',schedule);
    await page.click('#send');
    await page.locator('#inspect[open]').filter({hasText:'Tool-assisted result'}).waitFor();
    const scheduleRecord=await page.textContent('#source');
    check(scheduleRecord.startsWith('[7,12,9]')&&scheduleRecord.includes('J1')&&
      await page.inputValue('#ask')===schedule,'Schedule must preserve the original task and rows');
    await page.click('#inspect button');
    if(!plain)await page.selectOption('#mode',originalMode);
    await page.fill('#ask','Build a responsive dashboard');
    await page.click('#preview');
    await page.locator('#inspect[open]').filter({hasText:'Frontend design · Automatic'}).waitFor();
    await page.click('#inspect button');
    await page.click('#send');
    await page.locator('#messages .label').filter({hasText:'Frontend design · Automatic'}).waitFor();
    await page.click('#reset');
    await page.waitForSelector('#intro');
    let confirmations=0;
    const countConfirm=r=>{if(r.method()==='POST'&&r.url().endsWith('/api')&&r.postDataJSON().op==='confirm')confirmations++;};
    page.on('request',countConfirm);
    await page.fill('#ask','RELOAD MID REPLY');
    await page.press('#ask','Enter');
    await page.locator('.answer').filter({hasText:'First'}).waitFor();
    check((await page.textContent('#status')).replace(/\D/g,'').includes('16384'),'Missing automatic reply limit');
    await page.reload();
    await page.locator('#status').filter({hasText:'Reconnected · Generating'}).waitFor();
    check(await page.isDisabled('#send')&&!await page.getByText('private',{exact:true}).count(),
      'Reload exposed reasoning or enabled duplicate submissions');
    await page.locator('#status').filter({hasText:'Reply complete'}).waitFor();
    page.off('request',countConfirm);
    check(confirmations===(background?0:1)&&await page.locator('#messages article').count()===2&&
      await page.textContent('.answer')==='First part and last','Reload lost or duplicated the answer');
    await page.click('#reset');
    await page.waitForSelector('#intro');
    if(background){
      await page.fill('#ask','UNCLEAR choose fee');
      await page.press('#ask','Enter');
      await page.waitForSelector('#task-panel[open]');
      await page.reload();
      await page.waitForSelector('#task-panel[open]');
      check(!await page.locator('#messages article').count(),'Private reply leaked');
      await page.click('#accept-rule');
      await page.locator('#status').filter({hasText:'tokens reused'}).waitFor();
      check(await page.textContent('.answer')==='83','Resumed confirmation lost');
      await page.fill('#ask','BROKEN CHECK');
      await page.press('#ask','Enter');
      await page.waitForSelector('#check-failed[open]');
      await page.reload();
      await page.getByRole('button',{name:'Continue without checking'}).click();
      await page.locator('#status').filter({hasText:'tokens reused'}).waitFor();
      check(await page.locator('#messages article').count()===4,'Lost previous history');
      console.log('Background generation, rejoin and pending decisions passed.');
      return;
    }
    await page.fill('#ask','BROKEN CHECK');
    await page.press('#ask','Enter');
    await page.waitForSelector('#check-failed[open]');
    await page.keyboard.press('Escape');
    check(!await page.locator('#messages article').count()&&await page.inputValue('#ask')==='BROKEN CHECK',
      'Failed task check lost the draft or submitted it');
    await page.click('#send');
    const direct=page.waitForRequest(r=>r.method()==='POST'&&r.postDataJSON().op==='confirm');
    await page.getByRole('button',{name:'Continue without checking'}).click();
    await page.locator('#status').filter({hasText:'tokens reused'}).waitFor();
    const retry=(await direct).postDataJSON();
    check(retry.unchecked===true&&retry.think==='short'&&retry.question==='BROKEN CHECK'&&
      await page.getAttribute('#task-switch','aria-checked')==='true'&&
      await page.locator('#messages article').count()===2&&!await page.locator('.task-outline').count(),
      'Unchecked continuation changed the user request, settings or transcript');
    await page.click('#reset');
    await page.waitForSelector('#intro');
    await page.click('#fixed-box summary');
    await page.fill('#ask','UNCLEAR fee request');
    const fixed='  001 <img>\n-40  ';
    await page.fill('#fixed',fixed);
    await page.click('#preview');
    await page.waitForSelector('#inspect[open]');
    check((await page.textContent('#source')).includes(fixed)&&!await page.isVisible('#task-panel'),'Task preview');
    await page.click('#inspect button');
    await page.click('#send');
    await page.waitForSelector('#task-panel[open]');
    check(await page.textContent('#task-prompt')==='Gross or net?'&&
      (await page.textContent('#task-original')).includes(fixed)&&
      !await page.locator('#task-panel b,#task-panel img').count()&&
      !await page.locator('#messages article').count(),'Premature reply or unsafe task rendering');
    check(await page.evaluate(()=>document.querySelector('#task-panel').scrollWidth<=document.querySelector('#task-panel').clientWidth),'Task panel overflow');
    await page.click('#confirm-task');
    check(await page.isVisible('#task-panel'),'Skipped a required clarification');
    await page.click('#edit-task');
    check(await page.inputValue('#fixed')===fixed,'Editing dropped supplied data');
    await page.click('#send');
    await page.waitForSelector('#task-panel[open]');
    await page.fill('#detail','Net only.');
    await page.click('#confirm-task');
    await page.locator('#status').filter({hasText:'tokens reused'}).waitFor();
    const text=await page.textContent('#messages');
    check(text.includes(fixed)&&text.includes('Net only.')&&!text.includes('Compare amounts')&&
      !text.includes('hidden test string')&&await page.inputValue('#think')==='short'&&
      await page.getAttribute('#task-switch','aria-checked')==='true'&&
      !await page.inputValue('#fixed')&&!await page.isVisible('#fixed'),'Clarification or sticky task check failed');
    await page.fill('#ask','Use gross receipts.');
    await page.press('#ask','Shift+Enter');
    check(await page.inputValue('#ask')==='Use gross receipts.\n','Shift+Enter should insert a line');
    await page.press('#ask','Enter');
    await page.waitForSelector('.task-outline[open]');
    await page.locator('#status').filter({hasText:'tokens reused'}).waitFor();
    check(!await page.isVisible('#task-panel')&&await page.locator('#messages article').count()===4&&
      (await page.textContent('.task-outline')).includes('Check <b>fees</b>Compare amounts.')&&
      !await page.locator('.task-outline b').count(),'Clear task did not show the plan and continue safely');
    await page.click('#reset');
    await page.waitForSelector('#messages article',{state:'detached'});
    check(!await page.locator('#draft-ahead').count(),'Unexpected separate drafting switch');
    const plan=async()=>{
      await page.fill('#ask','UNCLEAR choose receipts');
      await page.click('#send');
      await page.locator('#draft-progress').filter({hasText:'Draft ready'}).waitFor();
      check(!await page.locator('#assumption b').count()&&!await page.locator('#messages article').count(),
        'Draft or markup leaked before confirmation');
    };
    await plan();
    await page.keyboard.press('Escape');
    await page.waitForSelector('#send:enabled');
    check(!await page.locator('#messages article').count(),'Escape published draft');
    await plan();
    await page.click('#accept-rule');
    await page.locator('#status').filter({hasText:'Confirmed draft'}).waitFor();
    check((await page.textContent('#messages')).includes('Use <b>net</b> receipts.'),'Confirmed rule missing');
    await page.fill('#ask','Create area.py with area(w, h) returning width times height.\nUNCLEAR choose again for fees.py');

    await page.click('#send');
    await page.waitForSelector('#assumption-box');
    await page.locator('#draft-progress').filter({hasText:'Draft ready'}).waitFor();
    check((await page.textContent('#task-plan')).includes('area.py')&&
      !(await page.textContent('#task-panel')).includes('def area('),'Private component visibility');
    const redirect=page.waitForRequest(r=>r.method()==='POST'&&r.postDataJSON().op==='redirect');
    await page.fill('#detail','Gross receipts only.');
    check(await page.isDisabled('#accept-rule'),'Typed correction can be ignored');
    await page.click('#confirm-task');
    await page.locator('#status').filter({hasText:'tokens reused'}).waitFor();
    await redirect;
    const corrected=await page.locator('#messages .user').last().textContent();
    check(corrected.includes('Gross receipts only.')&&!corrected.includes('net')&&
      !(await page.textContent('#status')).includes('Confirmed draft'),'Correction reused wrong draft');
    await page.click('#reset');
    await page.waitForSelector('#messages article',{state:'detached'});
    check(await page.getAttribute('#task-switch','aria-checked')==='true','Check task missing after reset');
    if(plain){
      await page.click('#options');
      check(await page.getAttribute('#idle-review','aria-checked')==='true','Idle review default');
      await page.getByRole('button',{name:'About Idle review'}).click();
      check(await page.isVisible('#idle-help')&&(await page.textContent('#idle-help')).includes('short delay'),'Review help');
      await page.keyboard.press('Escape');
      await page.click('#idle-review');
      await page.click('#response-options form button');
      await page.fill('#ask','Implement fee(n) in Python.\nassert fee(3) == 7');
      await page.click('#send');
      await page.waitForSelector('#send:enabled');
      check(!await page.locator('.idle-panel').count(),'Disabled idle review');
      await page.click('#reset');
      await page.waitForSelector('#messages article',{state:'detached'});
      await page.fill('#ask','Check membership in JavaScript. Include age 18.');
      await page.click('#send');
      await page.locator('.idle-panel.has-finding').filter({hasText:'Excluded boundary'}).waitFor();
      check((await page.textContent('.idle-evidence')).includes('untested'),'Missing model review evidence');
      await page.click('#review-button');
      check(await page.isHidden('#project-monitor')&&await page.isVisible('#review-count'),'Plain review alert');
      await page.getByRole('button',{name:'Elaborate'}).click();
      check(await page.isVisible('#copy-warning')&&await page.isHidden('#review-count'),'Last answer details');
      await page.keyboard.press('Escape');
      await page.locator('#report-latest button',{hasText:'Recheck'}).click();
      await page.waitForSelector('#review-count');
      const queue=async()=>{
        await page.fill('#ask','Implement fee(n) in Python.\nassert fee(3) == 7');
        await page.click('#send');
        await page.locator('.idle-state').filter({hasText:'queued'}).waitFor();
      };
      await queue();
      await page.getByRole('button',{name:'Stop',exact:true}).click();
      check(!await page.locator('.idle-panel').count(),'Stopped check still showing');
      await queue();
      await page.fill('#ask','A new request');
      check(!await page.locator('.idle-panel').count(),'Typing did not cancel');
      await queue();
      const queuedAt=Date.now();
      const first=await page.locator('#messages .answer').last().textContent();
      await page.locator('.idle-panel.has-finding').waitFor({timeout:6500});
      check(Date.now()-queuedAt>=2600,'Idle review ran too soon');
      check((await page.textContent('.idle-evidence')).includes('fee(3)')&&
        !await page.locator('.second-opinion').count(),'Missing evidence or automatic review');
      check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Idle panel overflow');
      await page.click('.idle-repair');
      await page.locator('.second-opinion').filter({hasText:'Local recheck'}).waitFor();
      check((await page.textContent('.second-opinion')).includes('2 + 1')&&
        (await page.locator('#messages article:last-child > .answer').textContent())===first&&
        !await page.locator('.idle-panel').count(),'Repair lost original or repeated');
      await page.click('#reset');
      await page.waitForSelector('#messages article',{state:'detached'});
      check(await page.getAttribute('#idle-review','aria-checked')==='true','Idle review default after reset');
    }
  }
  await skipTask(page);
  await page.fill('#ask','Keep this draft.');
  const about=page.getByRole('button',{name:'About GA1A'});
  const panel=page.getByRole('dialog',{name:'About GA1A'});
  for(const width of [320,425,1150]){
    await page.setViewportSize({width,height:740});
    check(await page.textContent('.brand')==='Qwen4.GA1A'&&(await page.title()).endsWith(' · Qwen4.GA1A'),'Chat branding');
    check(await page.locator('header,header button').evaluateAll(items=>items.every(el=>el.scrollWidth<=el.clientWidth)),'Header overflow');
    await about.click();
    check(await panel.isVisible()&&(await panel.locator('.credit strong').innerText()).trim(),'Missing GA1A credit');
    check(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth),'About panel overflow');
    if(width===320)await panel.getByRole('button',{name:'Close'}).click();
    else await page.keyboard.press('Escape');
    check(await panel.isHidden()&&await about.evaluate(el=>el===document.activeElement),'About dismissal or focus');
    check(await page.inputValue('#ask')==='Keep this draft.','About changed draft');
    await page.click('#review-button');
    const help=page.getByRole('button',{name:'How to use Review'});
    const tip=page.locator('#report-help');
    if(width===1150)await help.hover();
    else if(width===425)await help.focus();
    else await help.click();
    await tip.waitFor();
    const instructions=await tip.innerText();
    check(['Options → Idle review','Review this project while idle','Cline','/ga1a/v1','never edits files']
      .every(part=>instructions.includes(part)),'Missing Review instructions');
    check(await tip.evaluate(el=>{
      const box=el.getBoundingClientRect(), bounds=el.closest('dialog').getBoundingClientRect();
      return box.height>100&&box.left>=bounds.left&&box.right<=bounds.right&&box.bottom<=bounds.bottom&&
        el.scrollWidth<=el.clientWidth;
    }),'Review help clipped');
    await page.keyboard.press('Escape');
    check(await tip.isHidden()&&await page.isVisible('#report'),'Help closed Review');
    check(plain?await page.isHidden('#monitor'):await page.getAttribute('#monitor','aria-checked')==='false',
      'Opening help changed monitoring');
    await page.keyboard.press('Escape');
    check(await page.inputValue('#ask')==='Keep this draft.','Review help changed draft');
  }
  await page.setViewportSize({width:375,height:740});
  await page.getByRole('button',{name:'Jetson power status'}).click();
  await page.waitForSelector('#power-panel[open]');
  await page.locator('#power-current').filter({hasText:'MAXN'}).waitFor();
  check((await page.textContent('#power-current')).includes('MAXN · 918 MHz'),'Missing GPU ceiling');
  check((await page.textContent('#power-thermal')).includes('48.2 °C'),'Missing temperature');
  check((await page.textContent('#power-panel')).includes('READ ONLY'),'Power control unclear');
  check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Power panel overflow');
  await page.click('#power-refresh');
  await page.locator('#power-thermal').filter({hasText:'48.2'}).waitFor();
  await page.click('#power-panel form button');
  check((await page.inputValue('#ask'))==='Keep this draft.','Lost draft');
  check(!await page.locator('#messages article').count(),'Power check sent a message');
  await page.setViewportSize({width:1150,height:760});
  if(plain){
    await page.locator('#privacy').filter({hasText:'No repository'}).waitFor();
    check(!page.url().includes('#'),'Link still visible');
    check(!await page.isVisible('aside')&&!await page.isVisible('#mode'),'Project controls visible');
    await page.setViewportSize({width:375,height:740});
    if(experiment){
      await page.fill('#ask','What integer does Python print for print(sum([37, 46]))? Reply with just the integer.');
      const think=experiment==='k16_alpha';
      if(think)await page.selectOption('#think','short');
      await page.click('#options');
      const selected=experiment.startsWith('k16')?'#experts':'#'+experiment;
      check(await page.isEnabled(selected),'Lab unavailable');
      await page.click(selected);
      if(think)await page.click('#calibrate');
      await page.click('#response-options form button');
      const label=await page.textContent('#options-summary');
      await page.click('#preview');
      await page.waitForSelector('#inspect[open]');
      check(label&&(await page.textContent('#source')).includes(label),'Preview omitted selection');
      await page.click('#inspect button');
      const answer=await send();
      const result=await page.textContent('#status');
      check(result.includes(label)&&result.includes('Thinking used')===think,'Incorrect mode or reasoning');
      check(!await page.isVisible('#options-summary')&&answer.trim()==='83','Wrong reply or stale selection');
      console.log('Live chat passed.',result);
      return;
    }
    if(!live){
      await page.click('#options');
      await page.click('#verify');
      await page.click('#response-options form button');
    }
    await page.fill('#ask','What is 100 minus 17? Reply with just the number.');
    check((await send()).includes('83'),'Unexpected calculation');
    await page.reload();
    await page.locator('.answer').waitFor();
    if(!live){
      check((await page.textContent('.second-opinion')).includes('repeated')&&
        await page.getAttribute('#verify','aria-checked')==='false','Check history or reset');
    }
    await page.click('#reset');
    await page.waitForSelector('#intro');
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Mobile overflow');
    console.log('Plain chat, reload and mobile reset passed.');
    return;
  }
  await page.getByText('Demo Warehouse').waitFor();
  check(await page.inputValue('#think')==='off','Thinking after task opt-out');
  if(!live){
    await page.setViewportSize({width:375,height:740});
    check(await page.inputValue('#repair')==='chat','Repair default');
    await page.selectOption('#repair','tests');
    await page.fill('#ask','Fix the rule. def pages(n): return n');
    await page.fill('#outcomes','PASS pages(1) expected 1');
    await page.click('#send');
    check((await page.textContent('#status')).includes('All supplied'),'Unexpected retry');
    await page.fill('#outcomes','PASS pages(1) expected 1\nPASS withheld\nFAIL pages(6) expected 2');
    await page.selectOption('#think','short');
    await page.click('#preview');
    await page.waitForSelector('#inspect[open]');
    const text=await page.textContent('#source');
    check(text.includes('512') && text.includes('FAIL pages(6)') && text.includes('PASS pages(1)') &&
      !text.includes('withheld'),'Test selection');
    await page.click('#inspect button');
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Repair overflow');
    await send();
    check(await page.inputValue('#repair')==='chat' && !await page.inputValue('#outcomes'),'Repair did not reset');
    await page.click('#reset');
    await page.waitForSelector('#intro');
    await skipTask(page);
    await page.setViewportSize({width:1150,height:760});
  }
  await page.selectOption('#think','failure');
  check((await page.textContent('#hint')).includes('Bug:'),'Missing failure hint');
  await page.fill('#ask','Bug: first turn should stay fast.');
  await page.click('#preview');
  await page.waitForSelector('#inspect[open]');
  check((await page.textContent('#source')).includes('Thinking · off'),'First turn budget');
  await page.click('#inspect button');
  await page.selectOption('#think','off');
  check(await page.locator('#think option[value="auto"]').count()===(trial?1:0),'Trial visibility');
  check(await page.locator('#think option[value="low"]').count()===(trial?1:0),'Low visibility');
  if(trial){
    await page.selectOption('#think','low');
    await page.fill('#ask','Review my edit.');
    await page.click('#preview');
    await page.waitForSelector('#inspect[open]');
    check((await page.textContent('#source')).includes('Thinking · low'),'Low preview');
    await page.click('#inspect button');
    await page.selectOption('#think','auto');
    await page.fill('#ask','Diagnose a race condition.');
    await page.click('#preview');
    await page.waitForSelector('#inspect[open]');
    check((await page.textContent('#source')).includes('Thinking · full'),'Auto budget');
    await page.click('#inspect button');
    await page.selectOption('#think','off');
  }
  const rule='Order IDs must be unique.';
  await page.fill('#ask',rule+' What is calculate_reserve(100)? Reply with just the number.');
  await page.click('#preview');
  await page.waitForSelector('#inspect[open]');
  check((await page.textContent('#source')).includes('stock - 17'),'Missing source');
  await page.click('#inspect button');
  check((await send()).includes('83'),'Unexpected calculation');
  await page.waitForSelector('.proposal');
  check(await page.locator('.note').count()===0,'Auto-save');
  await page.reload();
  await page.getByRole('button',{name:'Review',exact:true}).click();
  check(await page.inputValue('#note')===rule,'Incorrect suggested text');
  await page.fill('#note',rule+' The warehouse label is Sea Cliff.');
  await page.selectOption('#kind','decision');
  await page.click('#remember button');
  await page.waitForSelector('.note');
  check((await page.textContent('.note-type'))==='Decision','Note type');
  check(!await page.locator('.proposal').count(),'Stale proposal');
  await page.click('#reset');
  await page.waitForSelector('#intro');
  await skipTask(page);
  await page.selectOption('#mode','off');
  await page.fill('#ask','What is our warehouse label? Reply with just the name.');
  const answer=await send();
  if(live)check(answer.includes('Sea Cliff'),'Recall failed');
  if(live){
    await page.click('#reset');
    await page.waitForSelector('#intro');
    await skipTask(page);
    await page.selectOption('#think','full');
    await page.fill('#ask','What is 17 times 23? Reply with just the integer.');
    check((await send()).includes('391'),'Thinking arithmetic');
    check((await page.textContent('#status')).includes('Thinking used'),'No thinking signal');
  }
  await page.setViewportSize({width:375,height:740});
  await page.selectOption('#think','failure');
  await page.fill('#ask','Bug: expected 17 and got 83.');
  await page.click('#preview');
  await page.waitForSelector('#inspect[open]');
  check((await page.textContent('#source')).includes('Thinking · short'),'Follow-up budget');
  await page.click('#inspect button');
  check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Failure mode overflow');
  await page.selectOption('#think','short');
  await page.fill('#ask','Review this change.');
  await page.click('#preview');
  await page.waitForSelector('#inspect[open]');
  check((await page.textContent('#source')).includes('512'),'Short preview');
  await page.click('#inspect button');
  check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Mobile overflow');
  await page.fill('#note','LeaseTimer resets on retry.');
  await page.selectOption('#kind','fix');
  await page.fill('#scope','Billing.LeaseTimer');
  await page.click('#remember button');
  await page.locator('.note-type',{hasText:'Verified fix · Billing.LeaseTimer'}).waitFor();
  check(!await page.isVisible('#scope'),'Stale scope field');
  await page.fill('#ask','Where is LeaseTimer?');
  await page.click('#preview');
  await page.waitForSelector('#inspect[open]');
  check(!(await page.textContent('#source')).includes('LeaseTimer resets'),'Unrelated fix recalled');
  await page.click('#inspect button');
  await page.fill('#ask','Where is Billing.LeaseTimer?');
  await page.click('#preview');
  await page.waitForSelector('#inspect[open]');
  check((await page.textContent('#source')).includes('LeaseTimer resets'),'Fix recall');
  await page.click('#inspect button');
  await page.locator('.note button').first().click();
  await page.waitForFunction(()=>document.querySelectorAll('.note').length===1);
  await page.click('.note button');
  await page.waitForSelector('.note',{state:'detached'});
  if(!live){
    await page.click('#review-button');
    await page.waitForSelector('#monitor[aria-checked="false"]:enabled');
    await page.click('#monitor');
    await page.waitForSelector('#monitor[aria-checked="true"]');
    await page.keyboard.press('Escape');
    await page.selectOption('#mode','focus');
    await page.fill('#ask','Check calculate_reserve for empty stock.');
    await send();
    await page.waitForSelector('#review-count',{timeout:16000});
    await page.reload();
    await page.waitForSelector('#review-count');
    check((await page.title()).startsWith('(1) '),'Missing persistent tab alert');
    await page.setViewportSize({width:320,height:690});
    await page.click('#review-button');
    const card=page.locator('#report-list .finding').filter({hasText:'Negative reserve'});
    await card.getByText('Elaborate').click();
    await page.locator('#explain-body').filter({hasText:'Check the caller.'}).waitFor();
    check(!await page.locator('#explain-body b').count()&&await page.isVisible('#copy-warning'),'Unsafe explanation');
    check(await page.locator('#explanation').evaluate(el=>el.scrollWidth<=el.clientWidth),'Explanation overflow');
    await page.click('#copy-warning');
    await page.waitForFunction(()=>document.querySelector('#copy-status').textContent.length>0);
    await page.keyboard.press('Escape');
    await page.waitForSelector('#review-count',{state:'hidden'});
    await card.getByText('Recheck',{exact:true}).click();
    await page.waitForSelector('#review-count');
    await page.click('#recheck-all');
    await card.getByText('Rechecking…',{exact:false}).waitFor();
    await card.getByText('Propose fix').click();
    check((await page.inputValue('#ask')).includes('Clamp at zero.')&&await page.isHidden('#report'),'Fix draft');
    await page.click('#review-button');
    await card.getByText('Clear',{exact:true}).click();
    await card.waitFor({state:'detached'});
    await page.click('#clear-report');
    await page.waitForSelector('#monitor[aria-checked="false"]');
    check((await page.inputValue('#ask')).includes('Clamp at zero.'),'Review erased draft');
  }
  console.log('Preview, suggestion, reload, review, edited save, new chat, mobile and forget passed.', live?'Live recall passed.':'Mock responses.');
})().catch(e=>{console.error(e.message.split(/https?:/)[0]);process.exitCode=1})
  .finally(async()=>{child.kill('SIGINT');if(browser)await browser.close()});
