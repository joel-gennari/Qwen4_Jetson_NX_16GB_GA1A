// Exercise only the reviewed, integrated local example. Never load a worker directory.
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 const root=pathToFileURL(path.resolve(__dirname,'../../examples/arcfall')+path.sep).href;
 try {
   const errors=[];
   async function open(width,height,hasTouch=false) {
     const page=await browser.newPage({viewport:{width,height}, hasTouch});
     page.on('pageerror',e=>errors.push(e.message));
     await page.route('**/*',r=>{
       if(r.request().url().startsWith(root))return r.continue();
       errors.push('Request outside example');return r.abort();
     });
     await page.goto(root+'index.html');
     await page.waitForFunction(()=>typeof button!=='undefined' && !!button);
     return page;
   }
   const page=await open(1152,648);
   const verify=async fn=>assert.ok(await page.evaluate(fn),fn.toString());
   await verify(()=>mode==='menu');
   await page.keyboard.press('Enter');
   await verify(()=>mode==='play' && p.score===0 && p.hp===100 && bots.length===4);
   await page.keyboard.down('Space');
   await page.waitForFunction(()=>p.score===1);
   await page.keyboard.up('Space');
   await page.keyboard.down('KeyW');
   await page.waitForFunction(()=>p.y<10.25);
   await page.keyboard.up('KeyW');
   await page.keyboard.down('ArrowRight');
   await page.waitForFunction(()=>p.angle>-1.35);
   await page.keyboard.up('ArrowRight');
   await page.keyboard.press('KeyP');
   await verify(()=>mode==='paused');
   const paused=await page.evaluate(()=>p.time);
   await page.waitForTimeout(90);
   assert.equal(await page.evaluate(()=>p.time),paused);
   await page.keyboard.press('KeyP');
   await page.keyboard.press('KeyM');
   await verify(()=>mode==='play' && muted);
   await page.evaluate(()=>window.dispatchEvent(new Event('blur')));
   await verify(()=>mode==='paused' && !input.held && input.keys.size===0);
   console.log('Keyboard, pulse, movement, audio toggle, pause and blur passed');
   const checks=await page.evaluate(()=>{
     const check=(value,why)=>{if(!value)throw Error(why);};
     const near=(a,b)=>Math.abs(a-b)<1e-7;
     const q=fresh();
     for(const [dx,dy,t] of [[1,0,2.5],[-1,0,2.5],[0,1,.5],[0,-1,5.5],[0,0,99]]){
       check(near(cast(q.x,q.y,dx,dy).t,t),'bad axis '+[dx,dy,t]);
     }
     let rays=0, paths=0;
     for(let y=1;y<MAP.length-1;y++) for(let x=1;x<MAP[0].length-1;x++) {
       if(solid(x,y))continue;
       for(let i=0;i<35;i++) {
         const a=i*TAU/35+.00031, dx=Math.cos(a),dy=Math.sin(a);
         const {t}=cast(x+.5,y+.5,dx,dy);
         const wall=dist=>solid(x+.5+dx*dist,y+.5+dy*dist);
         check(t>0 && t<30 && !wall(t-.000001) && wall(t+.000001),'ray');
         rays++;
       }
     }
     for(const s of [0,1,-1]){
       const v=fresh();move(v,1,s,.02);
       check(near(Math.hypot(v.x-q.x,v.y-q.y),.092),'movement scale');
       for(let i=0;i<150;i++)move(v,1,s,.03);
       for(const a of [-.2,.2])for(const b of [-.2,.2])check(!solid(v.x+a,v.y+b),'player clipping');
     }
     const behind={x:8.5,y:12.5}, hidden={x:8.5,y:3.5}, front={x:8.5,y:7.5};
     check(!pick(q,[behind,hidden]),'occlusion');
     check(pick(q,[hidden,front])===front,'visible target');
     const pair=[front,hidden];pulse(q,pair);pulse(q,pair);
     check(q.score===1 && pair.length===1,'cooldown');
     for(const [x,y] of points) {
       const v=fresh(), group=[{x,y,delay:0}];
       for(let i=0;i<1200 && v.hp===100;i++){
         advance(v,group,.025);
         check(!solid(group[0].x,group[0].y),'sentry clipping');
       }
       check(v.hp<100,'unreachable spawn '+[x,y]);paths++;
     }
     return {rays,paths};
   });
   console.log('Geometry, collision and sentry routes',checks);
   await page.keyboard.press('Enter');
   // Simulate fixed-time play, without setting scores, HP or terminal states.
   const loss=await page.evaluate(()=>{
     for(let i=0;i<3600 && mode==='play';i++)frameStep(1/60);
     return [mode,p.hp];
   });
   assert.deepEqual(loss,['lost',0]);
   await page.keyboard.press('Enter');
   await verify(()=>p.hp===100 && p.score===0);
   const won=await page.evaluate(()=>{
     input.keys.add('Space');
     for(let i=0;i<3600 && mode==='play';i++){
       const b=bots.filter(b=>cast(p.x,p.y,b.x-p.x,b.y-p.y).t>=1)
         .sort((a,b)=>Math.hypot(a.x-p.x,a.y-p.y)-Math.hypot(b.x-p.x,b.y-p.y))[0];
       if(b)input.dx=(Math.atan2(b.y-p.y,b.x-p.x)-p.angle)/.0029;
       frameStep(1/60);
     }
     return [mode,p.score];
   });
   assert.deepEqual(won,['won',12]);
   await page.keyboard.press('Enter');
   await verify(()=>mode==='play' && !p.score && p.hp===100 && !input.held);
   console.log('Loss, win by aiming at visible sentries, and both restarts passed');
   await page.close();
   const mouse=await open(960,570);
   const [x,y]=await mouse.evaluate(()=>[button.x+25,button.y+25]);
   await mouse.mouse.click(x,y);
   await mouse.waitForFunction(()=>mode==='play');
   await mouse.mouse.down();
   await mouse.waitForFunction(()=>p.score===1);
   await mouse.mouse.up();
   await mouse.mouse.move(x+90,y);
   await mouse.waitForFunction(()=>Math.abs(p.angle+Math.PI/2)>.01,null,{timeout:3000});
   await mouse.close();
   const mobile=await open(390,844,true);
   await mobile.touchscreen.tap(...await mobile.evaluate(()=>[button.x+20,button.y+20]));
   await mobile.waitForFunction(()=>mode==='play');
   await mobile.touchscreen.tap(310,510);
   await mobile.waitForFunction(()=>p.score===1,null,{timeout:2500});
   await mobile.touchscreen.tap(195,32);
   await mobile.waitForFunction(()=>mode==='paused');
   await mobile.close();
   console.log('Mouse, mobile entry and touch pause passed');
   assert.deepEqual(errors,[]);
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
