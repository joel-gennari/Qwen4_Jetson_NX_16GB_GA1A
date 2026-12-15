// Disposable loopback bridge and synthetic notifications. Never touches the real model.
const {chromium}=require('playwright');
const child=require('child_process').spawn('python3',['-B','-u','-c',`
import editor,secrets,sys,review_transport
review_transport.Request.infer=lambda self,prompt: '{"concerns":[]}' if 'STAGE: SCAN' in prompt else '{"probes":[]}'
with editor.serve(secrets.token_urlsafe(32)) as api:
    print(api.review_link,flush=True)
    for line in sys.stdin:
        api.engine.review.cancel()
        if line.strip()=='overflow':
            turn=api.engine.usage.start(None)
            turn.update(status='context_overflow',steps=[dict(phase='answer',status='context_overflow',
                input_tokens=29697,max_output_tokens=3072,context_window=32768,over_by_tokens=1)])
        if line.strip()=='result':
            api.engine.delivered(dict(messages=[dict(role='user',content='<task>assert fee(3) == 7</task>')]),
                 ['<attempt_completion><result>def fee(n): return n*2</result></attempt_completion>'],'stop')
`],{cwd:__dirname,stdio:['pipe','pipe','inherit']});
let browser;
(async()=>{
  const url=await new Promise((resolve,reject)=>{
    child.stdout.once('data',data=>resolve(String(data).trim()));
    child.once('exit',()=>reject(Error('Fixture closed')));
  });
  browser=await chromium.launch({headless:true,channel:'chrome'});
  const page=await browser.newPage({viewport:{width:320,height:600}});
  page.setDefaultTimeout(6500);
  // Stub the clipboard to avoid overwriting the user's clipboard.
  await page.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:{
    writeText:async text=>window.copied=text
  }}));
  const wait=text=>page.locator('h2').filter({hasText:text}).waitFor();
  await page.goto(url.split('#')[0]);
  await wait('Private link required');
  await page.goto('about:blank');
  await page.goto(url);
  await wait('Waiting');
  if(page.url().includes('#'))throw Error('Review key still visible');
  const started=Date.now();
  child.stdin.write('result\n');
  await wait('Answer received');
  await wait('Example does not match');
  if(Date.now()-started<3000||!(await page.title()).includes('💡'))throw Error('Wrong timing or title');
  await page.click('#copy');
  if(!await page.evaluate(()=>window.copied.includes('fee(3)')&&document.documentElement.scrollWidth<=innerWidth))
    throw Error('Missing evidence or mobile overflow');
  await page.reload();
  await wait('Example does not match');
  child.stdin.write('cancel\n');
  await wait('Waiting');
  if(await page.isVisible('#copy')||await page.textContent('#evidence'))throw Error('Stale evidence');
  child.stdin.write('overflow\n');
  await page.locator('#outcome').filter({hasText:'Context full'}).waitFor();
  if(!(await page.textContent('#steps')).includes('1 over limit')||
     !await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    throw Error('Missing usage or mobile overflow');
  console.log('Cline panel passed usage, authentication, timing, warning, copy, reload and cancellation.');
})().catch(e=>{console.error(e.message.split(/https?:/)[0]);process.exitCode=1})
  .finally(async()=>{child.stdin.end();if(browser)await browser.close()});
