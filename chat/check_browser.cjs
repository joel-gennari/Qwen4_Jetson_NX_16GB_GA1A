// Run in chat with Playwright available. Only a temporary synthetic project is used.
const {chromium}=require('playwright');
const live=process.argv.includes('--live');
const trial=process.argv.includes('--trial');
const child=require('child_process').spawn('python3',['-B','-u','-c',`
import tempfile,os,pathlib,server,test_server
with tempfile.TemporaryDirectory() as td:
    home=pathlib.Path(td).resolve()
    os.environ['HOME']=str(home)
    os.environ['QWEN4_EXPERIMENTAL_AUTO']='${trial?'1':'0'}'
    root=test_server.fixture(home)
    ${live?'':'server.post=test_server.mock_model; server.capacity=lambda:32768'}
    with server.serve(root) as http:
        print('http://'+http.host+'/#'+http.key,flush=True)
        try: http.serve_forever()
        except KeyboardInterrupt: pass
`],{cwd:__dirname,stdio:['ignore','pipe','inherit']});
let browser;
(async()=>{
  const url=await new Promise((resolve,reject)=>{
    child.stdout.once('data',data=>resolve(String(data).trim()));
    child.once('exit',()=>reject(Error('Fixture closed')));
  });
  browser=await chromium.launch({headless:true,channel:'chrome'});
  const page=await browser.newPage({viewport:{width:1150,height:760}});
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
  await page.getByText('Demo Warehouse').waitFor();
  check(await page.inputValue('#think')==='off','Thinking default');
  check(await page.locator('#think option[value="auto"]').count()===(trial?1:0),'Trial visibility');
  if(trial){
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
  await page.selectOption('#think','short');
  await page.fill('#ask','Review this change.');
  await page.click('#preview');
  await page.waitForSelector('#inspect[open]');
  check((await page.textContent('#source')).includes('512'),'Short preview');
  await page.click('#inspect button');
  check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Mobile overflow');
  await page.fill('#note','LeaseTimer resets on retry.');
  await page.selectOption('#kind','fix');
  await page.click('#remember button');
  await page.locator('.note-type',{hasText:'Verified fix'}).waitFor();
  await page.fill('#ask','Where is LeaseTimer?');
  await page.click('#preview');
  await page.waitForSelector('#inspect[open]');
  check((await page.textContent('#source')).includes('LeaseTimer resets'),'Fix recall');
  await page.click('#inspect button');
  await page.locator('.note button').first().click();
  await page.waitForFunction(()=>document.querySelectorAll('.note').length===1);
  await page.click('.note button');
  await page.waitForSelector('.note',{state:'detached'});
  console.log('Preview, suggestion, reload, review, edited save, new chat, mobile and forget passed.', live?'Live recall passed.':'Mock responses.');
})().catch(e=>{console.error(e.message.split('http:')[0]);process.exitCode=1})
  .finally(async()=>{child.kill('SIGINT');if(browser)await browser.close()});
