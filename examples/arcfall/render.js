// Arcfall • software projection. A camera plane perpendicular to the view
// makes the DDA parameter the forward depth, even at the edges of the screen.
const TAU = Math.PI * 2;
const orange = '#ff592d', mint = '#70ffed', paper = '#f4f6ed';
function surface(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return c.getContext('2d');
}
function rect(c, color, x, y, w, h) {
  c.fillStyle = color; c.fillRect(x, y, w, h);
}
function poly(c, color, ...points) {
  c.beginPath();
  for (let i=0; i<points.length; i+=2) c.lineTo(points[i], points[i+1]);
  c.closePath(); c.fillStyle = color; c.fill();
}
function disc(c, color, x, y, r) {
  c.fillStyle = color; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill();
}
function glow(c, color, x, y, size) {
  const g = c.createRadialGradient(x,y,0,x,y,size);
  g.addColorStop(0,color); g.addColorStop(1,color.slice(0,7)+'00');
  rect(c,g,x-size,y-size,size*2,size*2);
}
function shade(c, top, bottom, y, h) {
  const g = c.createLinearGradient(0,y,0,y+h);
  g.addColorStop(0,top); g.addColorStop(1,bottom); return g;
}
function label(c, text, x, y, size, color=paper, align='left', style='bold') {
  c.fillStyle=color; c.font=style+' '+size+'px monospace'; c.textAlign=align;
  c.fillText(text,x,y);
}
let seed=54221;
function noise() {
  seed = (Math.imul(seed,1664525)+1013904223)>>>0;
  return seed/4294967296;
}
function skyline() {
  const c=surface(2400,410);
  rect(c,shade(c,'#182741','#e27773',60,264),0,0,2400,410);
  rect(c,shade(c,'#ffb77200','#ffb772',205,124),0,160,2400,250);
  for (let i=0;i<120;i++) rect(c,'#ffc3992b',noise()*2400,130+noise()*180,noise()*240,1+noise()*4);
  for (const x of [388,1500]) {
    glow(c,'#ffb052aa',x,251,152);
    disc(c,'#ffe3a4',x,251,56);
    for(let i=0;i<8;i++) rect(c,'#e77b62',x-58,250+i*7,116,1+i*.45);
  }
  for (let j=0;j<3;j++) {
    for (let x=0; x<2400;) {
      const w=12+Math.floor(noise()*50), tall=noise()>.89;
      const y=Math.floor(244+j*32+noise()*57-(tall?95:0));
      const ink=['#8a5462','#573e57','#272941'][j];
      rect(c,ink,x,y,w,410-y);
      rect(c,ink,x+4,y-7,w*.45,9);
      rect(c,'#ffb39066',x,y,2,410-y);
      if (tall) {
        rect(c,ink,x+w/2,y-49,2,51);
        rect(c,'#ffeece',x+w/2-1,y-51,4,3);
      }
      for(let k=0;k<20;k++) rect(c,'#ffb28b77',x+noise()*(w-4),y+noise()*124,3,1);
      x+=w;
    }
  }
  return c.canvas;
}
function wall(kind, dark) {
  const c=surface(128,192);
  const strip = kind===1 ? '#ff6d37' : mint;
  rect(c,shade(c,'#495568','#17202c',0,180),0,0,128,192);
  rect(c,'#151e2b',0,0,128,14);
  rect(c,'#8594a4',0,0,128,3);
  for(let y=20;y<160;y+=50) {
    rect(c,'#111827',0,y,128,2);
    rect(c,'#627482',0,y+2,128,1);
    for (const x of [10,114]) rect(c,'#111e2a',x,y+7,3,3);
  }
  for (const x of [0,119]) {
    rect(c,'#111722',x,0,9,192);
    rect(c,'#3b4555',x+2,4,4,184);
    rect(c,strip,x+3,20,2,24);
  }
  if (kind===0) {
    for(let i=0;i<8;i++) {
      rect(c,'#101726',25,80+i*4,78,3);
      rect(c,'#445565',25,82+i*4,78,1);
    }
  } else if (kind===1) {
    rect(c,'#aa4128',9,24,110,96);
    rect(c,'#ce532e',9,25,110,2);
    c.font='900 65px Arial'; c.fillStyle='#ffdcad'; c.fillText('07',26,94);
    label(c,'S E C T O R',64,110,9,'#ffcd97','center');
    for(let x=18;x<110;x+=16) poly(c,'#eb7843',x,132,x+8,132,x,145,x-8,145);
  } else {
    rect(c,'#202b39',20,40,88,80);
    for (let x=28;x<82;x+=24) poly(c,strip,x,60,x+12,60,x+30,80,x+12,100,x,100,x+18,80);
  }
  rect(c,'#0e1927',0,152,128,40);
  rect(c,'#35404d',0,177,128,14);
  for (const y of [7,162]) {
    rect(c,strip,15,y,98,4);
    rect(c,'#eeffff',16,y+1,96,1);
    glow(c,strip+'45',64,y,60);
  }
  for(let i=0;i<430;i++) rect(c,'#0c101833',noise()*128,noise()*192,1,noise()*6);
  if(dark) rect(c,'#07132866',0,0,128,192);
  return c.canvas;
}
function floorTexture() {
  const c=surface(128,128);
  rect(c,'#303b4b',0,0,128,128);
  rect(c,'#111c28',0,0,128,2); rect(c,'#111c28',0,0,2,128);
  rect(c,'#52606b',0,2,128,1); rect(c,'#52606b',2,0,1,128);
  for(let y=0;y<128;y+=32) rect(c,'#253342',0,y,128,1);
  for(const x of [7,121]) for(const y of [7,121]) rect(c,'#1b2732',x,y,3,3);
  for(let i=0;i<650;i++) rect(c,'#ffffff09',noise()*128,noise()*128,noise()*6,1);
  return c.getImageData(0,0,128,128).data;
}

// Sentry sprite with segmented armour, a recessed lens and paired lift pods.
function sentry() {
  const c=surface(512,512);
  c.translate(256,252);
  glow(c,'#ff451f66',0,0,240);
  for (const side of [1,-1]) {
    c.save(); c.scale(side,1);
    poly(c,'#0e1623',69,0,160,-145,154,-62,218,-101,201,43,140,100,115,87);
    poly(c,'#a8a7a1',78,-21,154,-156,144,-68,121,2);
    poly(c,'#4a5661',109,-18,154,-156,144,-68,121,2);
    poly(c,'#ff652f',124,-80,155,-156,150,-113);
    poly(c,'#080e17',119,-24,184,-54,211,-31,193,78,132,93);
    poly(c,'#d04a2a',121,-22,179,-52,198,-27,145,1);
    poly(c,'#ff8150',121,-22,180,-54,187,-47,134,-15);
    poly(c,'#374454',145,1,198,-27,182,57,143,73);
    for(let y=13;y<57;y+=11) poly(c,'#101723',155,y,180,y-10,179,y-5,155,y+5);
    glow(c,'#ff5325bf',161,91,72);
    poly(c,'#ff7438',140,88,179,78,155,164);
    poly(c,'#ffeebb',146,88,171,81,155,131);
    c.restore();
  }
  poly(c,'#101624',-134,-26,-86,-93,0,-116,86,-93,134,-26,105,66,41,121,-41,121,-105,66);
  poly(c,'#b5b5aa',-134,-26,-86,-93,0,-116,86,-93,134,-26,0,-50);
  poly(c,'#646e77',-80,-87,0,-109,78,-86,48,-58,-47,-58);
  poly(c,'#ff562b',-31,-108,0,-116,31,-108,15,-56,-15,-56);
  for(const side of [1,-1]) {
    c.save(); c.scale(side,1);
    poly(c,'#48525a',132,-18,108,59,44,112,61,53,109,32);
    poly(c,'#e4d4b7',132,-18,107,42,63,58,72,41,111,24);
    poly(c,'#e95127',100,63,53,100,63,70);
    poly(c,'#ff5c26',109,-7,88,20,34,28,45,3);
    glow(c,'#ff4b2066',71,12,47);
    c.restore();
  }
  disc(c,'#020914',0,1,65); disc(c,'#536170',0,1,54); disc(c,'#1a1e2b',0,3,50);
  disc(c,orange,0,3,41); disc(c,'#700e11',0,3,34);
  glow(c,'#ff3d14dd',0,3,96); disc(c,'#ff9a42',0,3,24); disc(c,'#fffde3',0,3,14);
  rect(c,'#ffd89888',-76,2,152,2);
  for(let x=-18;x<=18;x+=9) rect(c,'#556270',x,77,4,23);
  return c.canvas;
}

const sky=skyline(), enemy=sentry(), ground=floorTexture();
const walls=Array.from({length:6},(_,n)=>wall(n%3,n>=3));
const view=surface(800,450);
let floorPixels, depth;
function resizeView(w,h) {
  const scale=Math.min(1,960/w,640/h);
  view.canvas.width=Math.round(w*scale);
  view.canvas.height=Math.round(h*scale);
  floorPixels=view.createImageData(view.canvas.width,view.canvas.height);
  depth=new Float32Array(view.canvas.width);
}
function world(p,bots,clock,menu=false) {
  const c=view, W=c.canvas.width, H=c.canvas.height;
  const f=Math.max(W*.60,H*.58), mid=Math.round(H*(menu?.59:.5)+(p.bob||0));
  const ca=Math.cos(p.angle), sa=Math.sin(p.angle);
  const skyScale=H/550, offset=((p.angle/TAU*2400+2400)%2400);
  for(let left=-offset*skyScale;left<W;left+=2400*skyScale)
    c.drawImage(sky,left,mid-410*skyScale,2400*skyScale+1,410*skyScale);
  const buf=floorPixels.data;
  for(let y=mid;y<H;y++) {
    const z=.52*f/(y-mid+.5), step=z/f, fade=Math.min(1,z*.082);
    let X=p.x+ca*z+W*.5*sa*step, Y=p.y+sa*z-W*.5*ca*step;
    for(let i=y*W*4;i<(y+1)*W*4;i+=4,X-=sa*step,Y+=ca*step) {
      const u=Math.floor(128*X)&127, v=Math.floor(128*Y)&127;
      const tex=ground[(v*128+u)*4];
      const lane=(u<5 && Math.floor(X)%4===0)||(v<5 && Math.floor(Y)%4===0);
      const light=lane?0:Math.min(40,18/(1+Math.abs(X-8.5)))+fade*34;
      buf[i]=lane?233:tex*.68+light;
      buf[i+1]=lane?102:tex*.89+light*.64;
      buf[i+2]=lane?49:tex*1.14+light*.6;
      buf[i+3]=255;
    }
  }
  c.putImageData(floorPixels,0,0,0,mid,W,H-mid);
  c.imageSmoothingEnabled=false;
  for(let x=0;x<W;x++) {
    const q=(x-W*.5)/f, dx=ca-sa*q, dy=sa+ca*q;
    const hit=cast(p.x,p.y,dx,dy);
    const t=depth[x]=Math.max(.01,hit.t);
    const u=hit.side?p.x+t*dx:p.y+t*dy;
    const edge=hit.cellX===0 || hit.cellY===0 || hit.cellX===16 || hit.cellY===14;
    const h=edge?1.75:1.17;
    const y0=Math.floor(mid-f*(h-.52)/t), y1=Math.ceil(mid+f*.52/t);
    const kind=(hit.cellX*7+hit.cellY*13)%5;
    const tex=walls[(kind<3?kind:0)+3*hit.side];
    c.drawImage(tex,(u*128|0)&127,0,1,192,x,y0,1,y1-y0);
    c.globalAlpha=Math.min(.54,.029*t);
    rect(c,'#aa8997',x,y0,1,y1-y0); c.globalAlpha=1;
  }
  const sprites=[];
  for(const b of bots) {
    const dx=b.x-p.x,dy=b.y-p.y,z=dx*ca+dy*sa;
    if(z<=.05) continue;
    sprites.push({b,z,x:W*.5+f*(dy*ca-dx*sa)/z});
  }
  for(const {b,z,x} of sprites.sort((a,b)=>b.z-a.z)) {
    const size=f*.84/z, y=mid+Math.sin(clock*4+b.x)*size*.048;
    const l=Math.floor(x-size*.5), r=Math.ceil(x+size*.5);
    let start=-1;
    for(let j=Math.max(0,l);j<=Math.min(W,r);j++) {
      if(j<r && j<W && z<depth[j]) {if(start<0) start=j;continue;}
      if(start<0) continue;
      c.save(); c.beginPath(); c.rect(start,0,j-start,H); c.clip();
      c.fillStyle='#0a0d1a88'; c.beginPath();
      c.ellipse(x,mid+f*.52/z,size*.39,size*.085,0,0,TAU); c.fill();
      c.drawImage(enemy,l,y-size*.5,size,size); c.restore();
      start=-1;
    }
  }
  return c.canvas;
}

function emitter(c, x, y, scale, recoil) {
  c.save(); c.translate(x,y+recoil*23); c.scale(scale,scale);
  poly(c,'#09121b',-110,22,-68,-98,-33,-160,33,-160,68,-98,110,22);
  for (const side of [-1,1]) {
    c.save(); c.scale(side,1);
    poly(c,'#151f2d',21,-146,41,-167,61,-156,117,-47,151,12,24,12);
    poly(c,'#788897',33,-142,42,-167,59,-158,75,-123,53,-96);
    poly(c,'#dde0d5',33,-142,42,-167,49,-153,45,-124);
    poly(c,'#364152',42,-92,76,-125,123,-39,80,-11);
    poly(c,'#e34b26',41,-94,52,-113,89,-59,78,-46);
    poly(c,'#16202b',82,-8,122,-38,138,8,73,10);
    poly(c,mint,54,-116,60,-122,76,-94,71,-86);
    c.restore();
  }
  poly(c,'#303946',-39,4,-28,-114,28,-114,39,4);
  rect(c,'#111623',-22,-113,44,89);
  for(let i=0;i<6;i++) rect(c,i<2+recoil*4?orange:mint,-14,-99+i*11,28,5);
  glow(c,'#43ffe548',0,-64,58);
  if(recoil>0) {
    c.globalAlpha=recoil;
    glow(c,'#00ffed',0,-170,125);
    poly(c,'#efffff',-13,-151,0,-260,13,-151);
  }
  c.restore();
}

function banner(c, text, x, y, size, color) {
  c.save(); c.translate(x,y); c.transform(.88,0,-.18,1,0,0);
  c.font='italic 1000 '+size+'px Arial, sans-serif';
  c.textAlign='left'; c.fillStyle=color; c.lineWidth=size*.032; c.strokeStyle=color;
  c.lineJoin='round'; c.strokeText(text,0,0); c.fillText(text,0,0); c.restore();
}
function badge(c,x,y,s) {
  c.save(); c.translate(x,y); c.scale(s,s);
  for(let i=0;i<3;i++) {
    const dx=i*12;
    poly(c,orange,dx,0,dx+9,0,dx+18,-20,dx+9,-20);
  }
  c.restore();
}
function menuArt(c,w,h,t) {
  const compact=w/h<1.05;
  const s=Math.min(w/1130,h/640);
  const bg=world({x:8.5,y:8.5,angle:-.8+Math.sin(t*.19)*.07},[],t,true);
  c.imageSmoothingEnabled=false;
  c.drawImage(bg,0,0,w,h);
  const veil=c.createLinearGradient(0,0,w,0);
  veil.addColorStop(0,'#050d18f5'); veil.addColorStop(.38,'#08101dcc');
  veil.addColorStop(.79,'#13132422'); veil.addColorStop(1,'#09132055');
  rect(c,veil,0,0,w,h);
  rect(c,shade(c,'#04091200','#050b17e8',h*.5,h*.5),0,0,w,h);
  if (compact) rect(c,shade(c,'#040b1400','#040b14d9',h*.28,h*.23),0,h*.28,w,h);
  const x=w*(compact?.58:.765), y=h*(compact?.235:.444);
  const hero=compact?w*.55:495*s;
  c.save(); c.translate(x,y); c.rotate(-.14);
  glow(c,'#ff752c4d',0,0,hero*.72);
  c.drawImage(enemy,-hero/2,-hero/2+Math.sin(t*2)*hero*.025,hero,hero);
  c.restore();
  for(let i=0;i<60;i++) {
    const k=((t*.16+i*.123)%1), px=(i*179.77)%w;
    rect(c,'#ff874d85',px+k*47,h-k*h*.63,1+i%3,1+i%3);
  }
}
function menuOverlay(c,w,h,mode,hover,p) {
  const mobile=w/h<1.05, s=mobile?Math.min(w/600,h/850):Math.min(w/1130,h/640);
  const x=w*.072,y=h*(mobile?.53:.432);
  const title=mode==='menu'?'ARCFALL':mode==='won'?'CLEARED':mode==='lost'?'OFFLINE':'PAUSED';
  const action=mode==='play'?null:mode==='menu'?'ENTER ARENA':mode==='paused'?'RESUME':'PLAY AGAIN';
  const hint=mode==='menu'?'Tag 12 sentries before your shield breaks.':mode==='paused'?
    'Run suspended. Return when ready.':p.score+' / 12 sentries   ·   '+p.time.toFixed(1)+'s';
  c.save(); c.translate(x,y); c.scale(s,s);
  badge(c,0,-119,.83);
  label(c,'SECTOR 07   /   SOLO ARENA',48,-121,17,orange);
  banner(c,title,0,0,109,paper);
  label(c,hint,3,48,19,'#dae5e9','left','normal');
  poly(c,hover?paper:orange,0,94,282,94,262,157,0,157);
  poly(c,'#0a1521',24,115,24,136,40,125);
  label(c,action,55,133,22,'#0a1521');
  if (!mobile) label(c,'[ ENTER ]',302,131,15,'#c2ccd6');
  c.restore();
  c.save(); c.translate(x,h-44*s); c.scale(s,s);
  if (navigator.maxTouchPoints>0) {
    label(c,'LEFT  Move    RIGHT  Aim    TAP  Fire',0,0,18);
  } else {
    if(mobile) c.scale(.51,.8);
    for(const [left,key,desc] of [[0,'W A S D','MOVE'],[194,'MOUSE / ← →','TURN'],[439,'CLICK / SPACE','PULSE'],[715,'P','PAUSE'],[838,'M','AUDIO']]) {
      label(c,key,left,0,16,paper);
      label(c,desc,left+key.length*10+13,0,14,'#9fabb9');
    }
  }
  c.restore();
  return {x,y:y+94*s,w:282*s,h:63*s};
}
