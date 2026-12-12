// Run in chat with Playwright available. Only a temporary synthetic project is used.
const {chromium}=require('playwright');
const plain=process.argv.includes('--plain');
const lan=process.argv.includes('--lan');
if(lan && process.argv.includes('--live'))throw Error('Use the loopback HTTPS check with mocks only.');
const live=process.argv.includes('--live');
const trial=process.argv.includes('--trial');
const child=require('child_process').spawn('python3',['-B','-u','-c',`
import tempfile,os,pathlib,server,test_server,socket,lan
with tempfile.TemporaryDirectory() as td:
    home=pathlib.Path(td).resolve()
    os.environ['HOME']=str(home)
    os.environ['QWEN4_EXPERIMENTAL_LOW']='${trial?'1':'0'}'
    os.environ['QWEN4_EXPERIMENTAL_AUTO']='${trial?'1':'0'}'
    root=${plain?'None':'test_server.fixture(home)'}
    ${live?'':'server.post=test_server.mock_model; server.capacity=lambda:32768'}
    def power_status():
        return dict(mode='MAXN',ceiling='918 MHz',thermal='Junction 48.2 °C',modes=['MAXN · 918 MHz','25W · 408 MHz'],
                    same_mask=['MAXN','25W'],notes=['Super is absent from the active power table.'])
    with server.serve(root,power_reader=power_status) as http:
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
  const send=async()=>{
    await page.click('#send');
    await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('tokens reused')||
      document.querySelector('.error'),null,{timeout:120000});
    check(!await page.locator('.error').count(),'Reply failed');
    return page.textContent('.answer');
  };
  await page.goto(url);
  await page.setViewportSize({width:375,height:740});
  await page.fill('#ask','Keep this draft.');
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
    await page.fill('#ask','What is 100 minus 17? Reply with just the number.');
    check((await send()).includes('83'),'Unexpected calculation');
    await page.reload();
    await page.locator('.answer').waitFor();
    await page.click('#reset');
    await page.waitForSelector('#intro');
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Mobile overflow');
    console.log('Plain chat, reload and mobile reset passed.');
    return;
  }
  await page.getByText('Demo Warehouse').waitFor();
  check(await page.inputValue('#think')==='off','Thinking default');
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
  await page.selectOption('#mode','off');
  await page.fill('#ask','What is our warehouse label? Reply with just the name.');
  const answer=await send();
  if(live)check(answer.includes('Sea Cliff'),'Recall failed');
  if(live){
    await page.click('#reset');
    await page.waitForSelector('#intro');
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
  console.log('Preview, suggestion, reload, review, edited save, new chat, mobile and forget passed.', live?'Live recall passed.':'Mock responses.');
})().catch(e=>{console.error(e.message.split(/https?:/)[0]);process.exitCode=1})
  .finally(async()=>{child.kill('SIGINT');if(browser)await browser.close()});
