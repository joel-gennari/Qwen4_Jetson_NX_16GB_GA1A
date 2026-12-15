'use strict';
const canvas=document.getElementById('arena'), ctx=canvas.getContext('2d',{alpha:false});
const input=controls(canvas), touches=new Map();
let w,h,button,hover=false,mode='menu',p=fresh(),bots=[],sparks=[],fired=0,hit=0;
let tapped=false;
let tick=0,respawn=0,spawnIndex=0,audio=null,muted=false,walking=0;
const points=[[8.5,7.5],[5.5,7.5],[12.5,8.5],[1.5,4.5],[14.5,10.5],[7.5,2.5],
              [11.5,5.5],[2.5,10.5],[12.5,13.5],[4.5,4.5],[9.5,7.5],[8.5,12.5]];
function resize(){
  w=canvas.width=window.innerWidth; h=canvas.height=window.innerHeight;
  resizeView(w,h);
}
window.addEventListener('resize',resize);
resize();
function chirp(from,to,duration,volume=.045,type='sine') {
  if (!audio || muted) return;
  const now=audio.currentTime, osc=audio.createOscillator(), amp=audio.createGain();
  osc.type=type; osc.frequency.setValueAtTime(from,now);
  osc.frequency.exponentialRampToValueAtTime(to,now+duration);
  amp.gain.setValueAtTime(volume,now); amp.gain.exponentialRampToValueAtTime(.0001,now+duration);
  osc.connect(amp); amp.connect(audio.destination); osc.start(); osc.stop(now+duration);
}
function addBot() {
  for(let i=0;i<points.length;i++) {
    const [x,y]=points[(spawnIndex++)%points.length];
    if (solid(x,y) || Math.hypot(x-p.x,y-p.y)<2.6 || bots.some(b=>Math.hypot(b.x-x,b.y-y)<1)) continue;
    bots.push({x,y,delay:.5}); return;
  }
}
function lock(){
  try { canvas.requestPointerLock?.()?.catch(()=>{}); } catch { /* Keyboard and drag still work. */ }
}
function clearInput() {
  tapped=false; input.keys.clear(); input.held=false; input.dx=0; touches.clear();
}
function start(mouse=false){
  if(mode!=='paused'){
    p=fresh(); bots=[]; spawnIndex=0; tick=0; respawn=0; sparks=[]; hit=fired=walking=0;
    for(let i=0;i<4;i++) addBot();
  }
  clearInput(); mode='play'; canvas.style.cursor='none';
  if (mouse) lock();
  try { audio ||= new AudioContext(); audio.resume().catch(()=>{}); } catch { audio=null; }
  chirp(210,660,.28);
}
function stop(next) {
  mode=next; clearInput(); canvas.style.cursor='default';
  if (document.pointerLockElement===canvas) document.exitPointerLock();
  if (next==='won') chirp(360,1320,.85);
  if (next==='lost') chirp(220,34,.85,.12,'triangle');
}
window.addEventListener('blur',()=>{ if(mode==='play') stop('paused'); });
document.addEventListener('visibilitychange',()=>{if(document.hidden && mode==='play') stop('paused');});
document.addEventListener('pointerlockchange',()=>{
  if(!document.pointerLockElement && mode==='play') stop('paused');
});
window.addEventListener('keydown',e=>{
  if (e.repeat) return;
  if(e.code==='KeyM') { muted=!muted; chirp(420,640,.1); }
  if(e.code==='Space' && mode==='play') tapped=true;
  if(e.code==='Enter' && mode!=='play') start();
  if(e.code==='KeyP'||e.code==='Escape'){
    if(mode==='play') stop('paused');
    else if(mode==='paused') start();
  }
});
function inside(x,y){
  return button && x>=button.x && x<=button.x+button.w && y>=button.y && y<=button.y+button.h;
}
canvas.addEventListener('mousemove',e=>{
  if(mode==='play'){
    if(!document.pointerLockElement && e.buttons===1) input.dx+=e.movementX;
  } else {
    hover=inside(e.clientX,e.clientY);
    canvas.style.cursor=hover?'pointer':'default';
  }
});
canvas.addEventListener('click',e=>{
  if(e.pointerType==='touch') return;
  if(mode!=='play' && inside(e.clientX,e.clientY)) start(true);
  else if(mode==='play' && !document.pointerLockElement) lock();
});
canvas.addEventListener('pointerdown',e=>{
  if(e.pointerType==='mouse'){
    if(mode==='play' && e.button===0) tapped=true;
    return;
  }
  e.preventDefault();
  const x=e.clientX,y=e.clientY;
  if(mode!=='play'){ if(inside(x,y)) start(); return; }
  if(y<66 && Math.abs(x-w/2)<38){stop('paused');return;}
  if(x>=w*.5) tapped=true;
  canvas.setPointerCapture(e.pointerId);
  touches.set(e.pointerId,{move:x<w*.5,x,y,u:x,v:y});
});
canvas.addEventListener('pointermove',e=>{
  const t=touches.get(e.pointerId);
  if(!t) return;
  if(!t.move) input.dx+=(e.clientX-t.u)*2.1;
  t.u=e.clientX; t.v=e.clientY;
});
for(const action of ['pointerup','pointercancel','lostpointercapture']){
  canvas.addEventListener(action,e=>touches.delete(e.pointerId));
}
function frameStep(dt) {
  const keys=input.keys;
  let f=Number(keys.has('KeyW')||keys.has('ArrowUp'))-Number(keys.has('KeyS')||keys.has('ArrowDown'));
  let s=Number(keys.has('KeyD'))-Number(keys.has('KeyA'));
  let fire=tapped||input.held||keys.has('Space');
  tapped=false;
  for(const t of touches.values()) {
    if(t.move) { f=(t.y-t.v)/46;s=(t.u-t.x)/46; }
    else fire=true;
  }
  p.angle+=input.dx*.0029+(keys.has('ArrowRight')-keys.has('ArrowLeft'))*dt*2.65;
  input.dx=0;
  move(p,f,s,dt);
  p.time+=dt; tick+=dt; p.cooldown=Math.max(0,p.cooldown-dt);
  p.hurt=Math.max(0,p.hurt-dt); fired=Math.max(0,fired-dt*11); hit=Math.max(0,hit-dt*5);
  walking=Math.min(1,Math.hypot(f,s));
  p.bob=Math.sin(tick*13)*walking*3;
  if(fire && !p.cooldown) {
    const tagged=pulse(p,bots);
    fired=1; chirp(700,92,.16,.042,'triangle');
    if(tagged){
      hit=1; respawn=.55; chirp(870,1580,.18,.07);
      for(let i=0;i<16;i++){
        const a=i*TAU/16;
        sparks.push({x:w/2,y:h/2,vx:Math.cos(a)*(110+150*noise()),vy:Math.sin(a)*190,ttl:.31});
      }
    }
  }
  if(p.state==='play'){
    const hp=p.hp;
    advance(p,bots,dt);
    if(p.hp<hp) chirp(92,41,.3,.14,'sawtooth');
    resolveRound(p);
    respawn-=dt;
    if(bots.length<4 && respawn<=0){addBot();respawn=.3;}
  }
  if(p.state!=='play') stop(p.state);
  for(const s of sparks){s.x+=dt*s.vx; s.y+=dt*s.vy; s.ttl-=dt;}
  sparks=sparks.filter(s=>s.ttl>0);
}

function hud(c) {
  const cx=w*.5,cy=h*.5, u=Math.min(w/760,h/560,1.4);
  emitter(c,cx+walking*6*Math.sin(tick*6),h+walking*3*Math.cos(tick*12),u,fired);
  const locked=pick(p,bots);
  const ink=locked?orange:paper;
  for(let i=0;i<4;i++){
    c.save(); c.translate(cx,cy); c.rotate(i*Math.PI/2);
    rect(c,'#03091088',-2,6+fired*5,4,11);
    rect(c,ink,-1,7+fired*5,2,9);
    if(hit>0){ c.rotate(Math.PI/4);rect(c,orange,-2,9,4,13); }
    c.restore();
  }
  disc(c,ink,cx,cy,2);
  for(const s of sparks) rect(c,orange,s.x,s.y,4,4);
  if(p.hurt>0) {
    const g=c.createRadialGradient(cx,cy,0,cx,cy,Math.hypot(cx,cy));
    g.addColorStop(.28,'#ff210000');g.addColorStop(1,'#fa3617ab');
    c.globalAlpha=p.hurt/.28;rect(c,g,0,0,w,h);c.globalAlpha=1;
  }
  rect(c,shade(c,'#06101cb8','#07111b00',0,118),0,0,w,130);
  rect(c,shade(c,'#040c1300','#040c13ab',h-110,110),0,h-110,w,110);
  const pad=Math.min(w*.05,33);
  badge(c,pad,43,.8);
  label(c,'SECTOR 07',pad+44,42,15);
  label(c,navigator.maxTouchPoints?'Ⅱ':muted?'MUTED  /  P Ⅱ':'P Ⅱ',cx,42,15,paper,'center');
  label(c,'TAGS',w-pad,36,13,orange,'right');
  label(c,p.score+' / 12',w-pad,66,25,paper,'right');
  const bar=Math.min(w*.32,210);
  label(c,'SHIELD   '+p.hp,pad,h-52,17,paper);
  rect(c,'#142032',pad,h-41,bar,10);
  rect(c,p.hp>30?mint:orange,pad,h-41,bar*p.hp/100,10);
  for(let i=1;i<10;i++) rect(c,'#12222d',pad+i*bar/10,h-41,2,10);
  const cell=Math.min(w/70,h/68,8), x=w-pad-cell*17,y=h-pad-cell*15;
  rect(c,'#041124c9',x,y,17*cell,15*cell);
  MAP.forEach((row,j)=>{for(let i=0;i<row.length;i++)
    if(row[i]==='#') rect(c,'#73909a88',x+i*cell,y+j*cell,cell,cell);});
  for(const b of bots) disc(c,orange,x+b.x*cell,y+b.y*cell,3);
  c.save();c.translate(x+p.x*cell,y+p.y*cell);c.rotate(p.angle);
  poly(c,mint,7,0,-4,-4,-4,4);c.restore();
  for(const t of touches.values()) if(t.move) {
    disc(c,'#f4fff82e',t.x,t.y,46);disc(c,'#f4fff899',t.u,t.v,15);
  }
}

let last=0;
function frame(ms) {
  let delta=Math.min(.1,(ms-last)/1000);last=ms;
  if(mode==='play') {
    while(delta>0 && mode==='play') {
      const step=Math.min(delta,1/60); frameStep(step);delta-=step;
    }
  }
  if(mode==='menu') menuArt(ctx,w,h,ms*.001);
  else {
    ctx.imageSmoothingEnabled=false;
    ctx.drawImage(world(p,bots,tick),0,0,w,h);
    if(mode==='play') hud(ctx);
    else rect(ctx,'#071120ce',0,0,w,h);
  }
  if(mode!=='play') button=menuOverlay(ctx,w,h,mode,hover,p);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
