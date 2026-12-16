// Only for the synthetic offline puzzle. No game code runs in Node.
const {chromium}=require('playwright');
const {randomBytes}=require('node:crypto');
const {levelChecks,rules,play,requireCase,fail}=require('./checks.cjs');
const scripts=['levels.js','rules.js','session.js','app.js'];
const ids=['board','level','moves','status','next','up','down','left','right','undo','restart'];

function markup(files) {
  const nonce=randomBytes(18).toString('base64');
  let html=files['index.html']||'<html><head></head><body></body></html>';
  const src=[];
  html=html.replace(/<script\b[^>]*>\s*<\/script\s*>/gi,tag=>{
    src.push(tag.match(/\bsrc\s*=\s*["'](?:\.\/)?([\w.-]+)["']/i)?.[1]);return '';
  });
  if(files['index.html']){
    requireCase(JSON.stringify(src)===JSON.stringify(scripts),'script_order',
      'End body with classic script tags for levels.js, rules.js, session.js and app.js in that order, src only.');
    requireCase(/<link\b[^>]*href\s*=\s*["'](?:\.\/)?style\.css["']/i.test(html),'stylesheet','Link the local file style.css.');
  }
  html=html.replace(/<link\b[^>]*>/gi,'');
  requireCase(!/<(?:script|style|iframe|svg|object|embed|form|base|img|audio|video|canvas|a\b)|\son[a-z]+\s*=|http-equiv|\sstyle\s*=/i.test(html),
    'static_page','Use plain semantic HTML without inline code, links, styles or embedded assets.');
  const policy='<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; base-uri \'none\'; form-action \'none\'; script-src \'nonce-'+nonce+'\'; style-src \'nonce-'+nonce+'\'">';
  const styles=files['style.css']||'';
  requireCase(!/url\s*\(|@import|<\/?style/i.test(styles),'plain_css','Use CSS only, no tags, imports, images or URLs.');
  let code='';
  for(const file of scripts) if(files[file]){
    const js=files[file];
    requireCase(!/<\/?script|(?:\b(?:eval|fetch|import|require|alert|prompt|open|setTimeout|setInterval|requestAnimationFrame|Worker|WebSocket|XMLHttpRequest)\s*\()|\b(?:localStorage|sessionStorage|location|indexedDB|navigator|parent|top\.|postMessage|document\.cookie)\b/i.test(js) && !/\bFunction\s*\(/.test(js),
      'offline_js','Use local game logic and DOM events only. Remove script tags, external access, timers, dialogs or dynamic execution.');
    code+='<script nonce="'+nonce+'">'+js+'</script>';
  }
  return policy+'<style nonce="'+nonce+'">'+styles+'</style>'+html.replace(/<\/body\s*>/i,code+'</body>');
}

async function checkPage(frame) {
  const info=await frame.evaluate(ids=>({
    missing:ids.filter(k=>document.querySelectorAll('#'+k).length!==1),
    controls:ids.slice(4).every(k=>document.querySelector('#'+k)?.tagName==='BUTTON'),
    title:document.querySelector('h1')?.textContent.toLowerCase().includes('lunar freight'),
    viewport:!!document.querySelector('meta[name="viewport"]')
  }),ids);
  requireCase(!info.missing.length,'ids','Require one element for each missing or duplicate id: '+info.missing.join(', '));
  requireCase(info.controls,'buttons','Use button elements with ids undo, restart, next, up, down, left and right.');
  requireCase(info.title&&info.viewport,'heading','Include viewport meta and h1 Lunar Freight.');
}
async function layout(page,frame,width,height) {
  await page.setViewportSize({width,height});
  await page.evaluate(([w,h])=>{const f=document.querySelector('iframe');f.width=w;f.height=h;},[width,height]);
  await page.evaluate(()=>document.querySelector('iframe').getBoundingClientRect().width);
  await frame.waitForFunction(([w,h])=>innerWidth===w&&innerHeight===h,
                              [width,height],{timeout:2000});
  const v=await frame.evaluate(()=>{
    const box=e=>{const {x,y,width,height}=e.getBoundingClientRect();return {x,y,width,height};};
    const board=document.getElementById('board');
    const tiles=Array.from(board.children,box);
    const css=sel=>getComputedStyle(document.querySelector(sel)).background;
    return {board:box(board),tiles,wide:document.documentElement.scrollWidth,
      hidden:getComputedStyle(document.querySelector('#next')).display==='none',
      colors:['.tile.player','.tile.wall','.tile.crate','.tile.pad'].map(css)};
  });
  const b=v.board, name=width<600?'mobile':'desktop';
  requireCase(b.width>=Math.min(width,height)*.45 && b.x>=-1 && b.y>=-1 && b.x+b.width<=width+1 &&
              b.y+b.height<=height+1 && Math.abs(b.width-b.height)<10 && v.wide<=width+2,
    'fit_'+name,'At '+width+'x'+height+' make #board a fully visible square at least 45vmin with no horizontal page overflow. Observed '+Math.round(b.width)+'x'+Math.round(b.height)+' at '+Math.round(b.x)+','+Math.round(b.y)+'.');
  const t=v.tiles;
  requireCase(t.length===49 && t.every((r,i)=>r.width>12&&r.height>12&&
    Math.abs(r.x-t[i%7].x)<2&&Math.abs(r.y-t[i-i%7].y)<2) &&
    t[6].x>t[0].x+b.width*.68&&t[42].y>t[0].y+b.height*.68,
    'grid_'+name,'Set #board grid-template-columns and rows to repeat(7,1fr) with equal nonzero tiles.');
  requireCase(v.hidden,'hide_next','Ensure [hidden] is display:none even with button styles.');
  requireCase(new Set(v.colors).size>=3,'contrast','Use distinct background colors for walls, player and crate tiles.');
}
async function run({key,files}){
  const src=markup(files);
  const browser=await chromium.launch({channel:'chrome',chromiumSandbox:true,headless:true});
  try{
    const context=await browser.newContext({offline:true,serviceWorkers:'block',acceptDownloads:false});
    const page=await context.newPage();
    let external=false, error=false;
    await context.route('**/*',r=>{external=true;return r.abort();});
    await page.route('https://trial.invalid/', r=>r.fulfill({contentType:'text/html',body:'<!doctype html><body></body>'}),{times:1});
    await page.goto('https://trial.invalid/');
    page.on('dialog',d=>{external=true;d.dismiss().catch(()=>{});});
    page.on('pageerror',()=>{error=true;});
    await page.evaluate(html=>new Promise(done=>{
      document.body.style.margin='0';
      const f=document.createElement('iframe');
      f.sandbox='allow-scripts';f.style.border='0';f.width=1280;f.height=800;
      f.onload=()=>done(true);f.srcdoc=html;document.body.appendChild(f);
    }),src);
    const frame=page.frames()[1];
    if(!frame)throw Error('Missing frame');
    if(error)fail('syntax','The browser reported an error on load. Check JavaScript syntax, declared API names and DOM initialization.');
    if(key==='levels')levelChecks(await frame.evaluate(()=>levels()));
    if(key==='rules')await rules(frame);
    if(key==='session')await play(frame,false);
    if(key==='page')await checkPage(frame);
    if(key==='app'||key==='theme'){
      await checkPage(frame);
      await play(frame,true);
      if(key==='theme'){
        await layout(page,frame,1280,800);
        await layout(page,frame,390,844);
      }
    }
    requireCase(!error,'event_error','A browser exception occurred. Check event handlers and state transitions.');
    requireCase(!external,'external','Use no external URLs, dialogs, assets, network or navigation.');
  } finally {await browser.close();}
}
async function main(){
  const lines=[];
  for await (const chunk of process.stdin)lines.push(chunk);
  const data=JSON.parse(Buffer.concat(lines));
  try{await run(data);return [];}
  catch(e){
    if(e.failure)return e.failure;
    if(e.message?.includes('frame.evaluate:')||e.message?.includes('frame.evaluateHandle:'))
      return [{rule:'api_error',detail:'A required function raised an exception. Check the public API names, return values and input types.'}];
    throw e;
  }
}
main().then(result=>console.log(JSON.stringify(result))).catch(()=>{process.exitCode=2;});
