// Independent black box playthrough on the final, reviewed game.
// Read the painted DOM only. No access to the model, level data or game functions.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require('playwright');

function search(cells) {
  const positions=value=>cells.flatMap((items,i)=>items.includes(value)?[i]:[]);
  const walls=new Set(positions('wall')), goals=new Set(positions('pad'));
  const q=[{pos:positions('player')[0],boxes:positions('crate'),path:''}];
  const visited=new Set();
  for(let i=0;i<q.length;i++) {
    const state=q[i];
    if(state.boxes.every(pos=>goals.has(pos)))return state.path;
    const key=state.pos+'-'+state.boxes.slice().sort().join('.');
    if(visited.has(key)) continue;
    visited.add(key);
    for(const [letter,d] of [['L',-1],['R',1],['U',-7],['D',7]]) {
      const pos=state.pos+d;
      if(walls.has(pos)||pos<0||pos>=49)continue;
      const pushed=state.boxes.includes(pos);
      if(pushed && (state.boxes.includes(pos+d)||walls.has(pos+d))) continue;
      q.push({pos,boxes:state.boxes.map(t=>t===pos?t+d:t),path:state.path+letter});
    }
  }
  throw Error('Unsolvable visible board');
}

const ids={L:'left',R:'right',U:'up',D:'down'};
const arrows={L:'ArrowLeft',R:'ArrowRight',U:'ArrowUp',D:'ArrowDown'};
const letters={L:'a',R:'d',U:'w',D:'s'};
const allowed=['index.html','levels.js','rules.js','session.js','app.js','style.css'];
async function exercise(browser,root,mobile,images,packed,reviewedRules){
  const viewport=mobile?{width:390,height:844}:{width:1280,height:800};
  const context=await browser.newContext({viewport,hasTouch:mobile,offline:true,
                                        serviceWorkers:'block',acceptDownloads:false});
  const page=await context.newPage(), errors=[];
  page.setDefaultTimeout(3500);
  page.on('pageerror',()=>errors.push('exception'));
  page.on('dialog',d=>{errors.push('dialog');d.dismiss().catch(()=>{});});
  await context.route('**/*',r=>{
    const name=allowed.find(file=>r.request().url()==='https://game.invalid/'+file);
    if(packed && name==='index.html')return r.fulfill({body:packed,contentType:'text/html'});
    if(!name||packed){errors.push('unexpected request');return r.abort();}
    const contentType=name.endsWith('.js')?'application/javascript':name.endsWith('.css')?'text/css':'text/html';
    const policy="default-src 'none'; script-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'";
    const source=name==='rules.js'&&reviewedRules?reviewedRules:path.join(root,name);
    return r.fulfill({body:fs.readFileSync(source),contentType,headers:{'Content-Security-Policy':policy}});
  });
  await page.goto('https://game.invalid/index.html');
  const read=id=>page.locator('#'+id).innerText();
  const tiles=()=>page.locator('#board > *').evaluateAll(nodes=>nodes.map(e=>Array.from(e.classList).sort()));
  const click=id=>mobile?page.locator('#'+id).tap():page.locator('#'+id).click();
  const steps=[];
  if(!mobile)console.log("Reachable transitions",await require("./transitions.cjs")(page));
  if(images)await page.screenshot({path:path.join(images,mobile?'phone.png':'desktop.png'),fullPage:true});
  for(let level=1;level<=4;level++){
    assert.equal(await read('level'),String(level));
    assert.equal(await read('moves'),'0');
    const initial=await tiles();
    assert.equal(initial.length,49);
    const route=search(initial);
    steps.push(route.length);
    await click(ids[route[0]]);
    assert.equal(await read('moves'),'1');
    await click('undo');
    assert.deepEqual(await tiles(),initial);
    await click(ids[route[0]]);await click('restart');
    assert.deepEqual(await tiles(),initial);
    assert.equal(await read('moves'),'0');
    let count=0;
    for(const d of route){
      if(mobile||level>2)await click(ids[d]);
      else await page.keyboard.press(level===1?arrows[d]:letters[d]);
      assert.equal(await read('moves'),String(++count));
    }
    assert.ok((await tiles()).filter(c=>c.includes('crate')).every(c=>c.includes('pad')));
    assert.match(await read('status'),/sector clear/i);
    assert.ok(await page.locator('#next').isVisible());
    await click('next');
  }
  assert.equal(await read('level'),'1');
  assert.equal(await read('moves'),'0');
  assert.deepEqual(errors,[]);
  await context.close();
  return steps;
}
async function main() {
  const root=path.resolve(__dirname,'../../examples/lunar-freight');
  const packed=process.argv.includes('--packed')?require('node:child_process').execFileSync(
    'python3',['-B','-c','from quality.freight80.pack import pack; print(pack(),end="")'],
    {cwd:path.resolve(__dirname,'../..')}):null;
  const repairs=process.argv[2]==='--reviewed-repairs'?process.argv.slice(3):null;
  if(repairs)assert.ok(repairs.length&&!packed&&repairs.every(name=>path.basename(name)==='rules.js'&&fs.statSync(name).isFile()));
  const browser=await chromium.launch({channel:'chrome',chromiumSandbox:true});
  try{
    if(repairs){
      for(const file of repairs)console.log('reviewed repair',await exercise(browser,root,false,null,null,file));
      return;
    }
    for(const phone of [false,true])console.log(phone?'touch':'desktop',await exercise(browser,root,phone,packed?null:process.argv[2],packed));
  }finally{await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
