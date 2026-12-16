'use strict';
// Default to an isolated fixture. --live reads a private loopback URL on stdin.
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const assert=require('node:assert/strict');
const fs=require('node:fs'), os=require('node:os'), path=require('node:path');
const {chromium}=require('playwright');
const live=process.argv.includes('--live');
const home=fs.mkdtempSync(path.join(os.tmpdir(),'document-check-'));
let child,browser,stage='start';

async function fixture(){
  if(live){
    const url=new URL(fs.readFileSync(0,'utf8').trim());
    assert.equal(url.hostname,'127.0.0.1');
    assert.equal(url.protocol,'http:');
    return url.href;
  }
  child=spawn('python3',['-Bu','-c',String.raw`
import server,test_server,io,json
server.capacity=lambda **_:32768
def model(path,data):
    if path=='tokenize':return test_server.mock_model(path,data)
    text=data['messages'][-1]['content'].split('Source document:\n')[-1]
    revised=text.replace('orange','blue') if 'orange' in text else text.replace('blue','green')
    row=dict(choices=[dict(delta=dict(content=revised),finish_reason='stop')])
    return io.BytesIO(b'data: '+json.dumps(row).encode()+b'\n\ndata: [DONE]\n')
server.post=model
with server.serve(None) as http:
    print(http.origin+'/#'+http.key)
    http.serve_forever()
`],{cwd:__dirname,env:{...process.env,HOME:home},stdio:['ignore','pipe','inherit']});
  return (await once(child.stdout,'data'))[0].toString().trim();
}

async function run(){
  const url=await fixture();
  browser=await chromium.launch({channel:'chrome'});
  const page=await browser.newPage();
  page.setDefaultTimeout(live?60000:5000);
  const errors=[],requests=[];
  page.on('pageerror',e=>errors.push(e.name));
  page.on('request',r=>{if(r.postData()) requests.push(r.postData());});
  await page.goto(url);
  const el=id=>page.locator('#'+id);
  await page.waitForFunction(()=>!document.querySelector('#attach').disabled);
  if(!live){
    stage='invalid attachment';
    await el('document-input').setInputFiles({name:'bad.txt',mimeType:'text/plain',buffer:Buffer.from([255])});
    await page.getByText(/Could not read this file/).waitFor();
    assert.equal(await el('document').isVisible(),false);
  }
  for(const [ext,source] of [['txt','The boat is orange.'],['md','# Harbor\n\nThe boat is orange.'],
      ['html','<html><body>The boat is orange.</body></html>']]){
    stage=ext+' attach';
    const mobile=ext==='md', name='private-example.'+ext;
    await page.setViewportSize(mobile?{width:375,height:667}:{width:1152,height:810});
    const encode=s=>mobile?'\uFEFF'+s.replaceAll('\n','\r\n'):s;
    const original=path.join(home,name);
    fs.writeFileSync(original,encode(source));
    const before=requests.length;
    if(ext==='html'){
      await page.evaluate(({name,source})=>{
        const dataTransfer=new DataTransfer();
        dataTransfer.items.add(new File([source],name));
        document.dispatchEvent(new DragEvent('drop',{dataTransfer,bubbles:true,cancelable:true}));
      },{name,source});
    }else{
      const chooser=page.waitForEvent('filechooser');
      await el('attach').click();
      await (await chooser).setFiles(original);
    }
    await el('doc-ask').waitFor();
    assert.equal(await el('doc-page').textContent(),source);
    assert.ok(!requests.slice(before).some(r=>r.includes('boat')||r.includes(name)));
    stage=ext+' send';
    const instruction='Change only the word orange to blue. Preserve everything else including punctuation.';
    await el('doc-ask').fill(instruction);
    await el('doc-ask').press('Enter');
    await el('doc-send').waitFor();
    assert.ok(await el('doc-save').isVisible());
    const edits=requests.slice(before).map(r=>JSON.parse(r)).filter(r=>r.op==='document');
    assert.deepEqual(edits,[{op:'document',format:ext,text:source,instruction}]);
    stage=ext+' review';
    assert.equal(await page.locator('#doc-page del').textContent(),'orange');
    assert.equal(await page.locator('#doc-page ins').textContent(),'blue');
    assert.equal(await page.locator('#doc-page :not(del,ins)').count(),0);
    assert.ok(await el('document').evaluate(d=>d.scrollWidth<=d.clientWidth));
    if(!live&&process.env.DOC_SHOTS)await page.screenshot({path:path.join(process.env.DOC_SHOTS,ext+'.png')});
    await page.click('[data-view=original]');
    assert.equal(await el('doc-page').textContent(),source);
    let expected=source.replace('orange','blue');
    if(!live&&mobile){
      await el('doc-ask').fill('Change blue to green.');
      await el('doc-send').click();
      await page.locator('#doc-page ins').getByText('green').waitFor();
      expected=expected.replace('blue','green');
    }
    await page.click('[data-view=edited]');
    assert.equal(await el('doc-page').textContent(),expected);
    stage=ext+' save';
    const next=page.waitForEvent('download');
    await el('doc-save').click();
    const download=await next;
    assert.equal(download.suggestedFilename(),'private-example - edited.'+ext);
    assert.equal(fs.readFileSync(await download.path(),'utf8'),encode(expected));
    assert.equal(fs.readFileSync(original,'utf8'),encode(source));
    await el('doc-close').click();
    assert.equal(await el('doc-page').textContent(),'');
    console.log(ext+' attach, edit, review, copy and original passed');
  }
  stage='passage';
  const line='The boat is orange.';
  const contents='⚓ Harbour notes\r\n\r\n'+line+'\r\n\r\nKeep this orange line unchanged.';
  const file=path.join(home,'log.md');
  fs.writeFileSync(file,contents);
  await el('document-input').setInputFiles(file);
  await el('doc-ask').waitFor();
  await el('doc-page').evaluate((page,line)=>{
    const node=page.firstChild, start=node.data.indexOf(line);
    window.getSelection().setBaseAndExtent(node,start+line.length+1,node,start-1);
  },line);
  await el('doc-selection').waitFor();
  if(!live){
    const before=requests.length;
    await el('doc-ask').fill('Edit');
    page.once('dialog',dialog=>dialog.dismiss());
    await el('doc-send').click();
    assert.ok(!requests.slice(before).some(r=>r.includes('boat')));
  }
  await el('doc-selection').click();
  assert.equal(await page.locator('#doc-page mark').textContent(),line);
  if(!live&&process.env.DOC_SHOTS)await page.screenshot({path:path.join(process.env.DOC_SHOTS,'selection.png')});
  let latest=line;
  for(const [old,next] of [['orange','blue'],['blue','green']]){
    const before=requests.length;
    await el('doc-ask').fill('Replace '+old+' with '+next+'. Leave the other words unchanged.');
    await el('doc-send').click();
    await el('doc-send').waitFor();
    const edits=requests.slice(before).map(r=>JSON.parse(r)).filter(r=>r.op==='document');
    assert.equal(edits.length,1);
    assert.equal(edits[0].text,latest);
    latest=latest.replace(old,next);
    await page.click('[data-view=edited]');
    assert.equal(await page.locator('#doc-page mark').textContent(),latest);
  }
  await el('doc-selection').click();
  assert.equal(await page.locator('#doc-page mark').count(),0);
  const saved=page.waitForEvent('download');
  await el('doc-save').click();
  assert.equal(fs.readFileSync(await (await saved).path(),'utf8'),contents.replace(line,latest));
  assert.equal(fs.readFileSync(file,'utf8'),contents);
  await el('doc-close').click();
  console.log('Scoped revisions, unchanged surroundings and full-file download passed');
  if(!live){
    stage='cancel';
    await el('document-input').setInputFiles(path.join(home,'private-example.txt'));
    await page.route('**/api',route=>{
      if(route.request().postDataJSON().op!=='document')return route.continue();
    });
    await el('doc-ask').fill('Cancel this');
    await el('doc-send').click();
    await el('doc-cancel').click();
    await page.getByText('Edit cancelled.').waitFor();
    assert.ok(await el('doc-save').isHidden());
    await page.keyboard.press('Escape');
    assert.ok(await el('document').isHidden());
  }
  assert.deepEqual(errors,[]);
}
run().catch(e=>{
  console.error(stage+' failed',live?e.name:e.message);
  process.exitCode=1;
}).finally(async()=>{
  if(browser)await browser.close();
  if(child)child.kill();
  fs.rmSync(home,{recursive:true,force:true});
});
