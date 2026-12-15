function advance(p, bots, dt) {
  const R = 0.18;
  const field = distances(p);
  function clear(x,y) {
    return !solid(x-R,y-R) && !solid(x+R,y-R) && !solid(x-R,y+R) && !solid(x+R,y+R);
  }
  for (let i = 0; i < bots.length; i++) {
    const b = bots[i];
    b.delay -= dt;
    const dx = p.x - b.x;
    const dy = p.y - b.y;
    const dist = Math.sqrt(dx * dx + dy * dy);
    const visible = dist === 0 || cast(b.x,b.y,dx,dy).t >= 1;
    if (dist > 0.48) {
      let tx=p.x, ty=p.y;
      // Route around blind corners. Leave room for the full body, not just the ray.
      if (!visible || b.stuck) {
        const x = Math.floor(b.x), y = Math.floor(b.y);
        let best = field[y][x];
        for (const [u,v] of steps) {
          if (field[y+v][x+u] < best) {
            best = field[y+v][x+u]; tx=x+u+.5; ty=y+v+.5;
          }
        }
      }
      const d=Math.hypot(tx-b.x,ty-b.y);
      const step=Math.min(1,1.1*dt/Math.max(.001,d));
      const nx=b.x+(tx-b.x)*step, ny=b.y+(ty-b.y)*step;
      const beforeX=b.x, beforeY=b.y;
      if (clear(nx,b.y)) b.x=nx;
      if (clear(b.x,ny)) b.y=ny;
      b.stuck=Math.hypot(b.x-beforeX,b.y-beforeY)<dt*.1;
    }
    if (visible && dist < 0.75 && b.delay <= 0) {
      p.hp = Math.max(0, p.hp - 12);
      p.hurt = 0.28;
      b.delay = 1.1;
    }
  }
}

const steps=[[1,0],[-1,0],[0,1],[0,-1]];
let lastField=null, lastTile=-1;
function distances(p) {
  const tile=Math.floor(p.y)*MAP[0].length+Math.floor(p.x);
  if(tile===lastTile) return lastField;
  const field=MAP.map(row=>Array(row.length).fill(Infinity));
  const q=[[Math.floor(p.x),Math.floor(p.y)]];
  field[q[0][1]][q[0][0]]=0;
  for(let i=0;i<q.length;i++){
    const [x,y]=q[i];
    for(const [u,v] of steps){
      if(!solid(x+u,y+v) && field[y+v][x+u]===Infinity){
        field[y+v][x+u]=field[y][x]+1;
        q.push([x+u,y+v]);
      }
    }
  }
  lastTile=tile; lastField=field;
  return field;
}
