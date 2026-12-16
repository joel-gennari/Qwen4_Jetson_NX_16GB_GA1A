// Trusted host-side oracles. Game files are data, never imported by Node.
const delta = {up:-7, down:7, left:-1, right:1};
function fail(rule,detail) {
  const e = new Error(rule);
  e.failure = [{rule,detail}]; throw e;
}
function requireCase(ok,rule,detail){ if(!ok)fail(rule,detail); }

function initial(rows) {
  const text=rows.join('');
  const where=c=>Array.from(text,(v,i)=>v===c?i:-1).filter(i=>i>=0);
  return {player:text.indexOf('P'), walls:where('#'), pads:where('O'), crates:where('C'), moves:0, won:false};
}
function oracle(s,dir){
  const d=delta[dir];
  if(s.won || !d) return s;
  const player=s.player+d, beyond=player+d;
  const crates=s.crates.slice(), i=crates.indexOf(player);
  if(s.walls.includes(player))return s;
  if(i>=0){
    if(s.walls.includes(beyond)||crates.includes(beyond))return s;
    crates[i]=beyond;
  }
  return {...s,player,crates,moves:s.moves+1,won:crates.every(c=>s.pads.includes(c))};
}
function solve(rows) {
  const q=[[initial(rows),[]]], seen=new Set();
  for(let i=0;i<q.length;i++){
    const [s,path]=q[i];
    const id=s.player+'|'+s.crates.slice().sort().join(',');
    if(seen.has(id))continue;
    if(s.won)return path;
    seen.add(id);
    for(const dir of Object.keys(delta)) {
      const next=oracle(s,dir);
      if(next!==s)q.push([next,path.concat(dir)]);
    }
  }
  return null;
}
function levelChecks(bank) {
  requireCase(Array.isArray(bank)&&bank.length===4,'count','levels() must return four grids.');
  const seen=new Set();
  return bank.map((rows,i)=>{
    const title='Level '+(i+1)+': ';
    requireCase(Array.isArray(rows)&&rows.length===7,'rows_'+i,title+'supply 7 rows.');
    rows.forEach((row,j)=>{
      requireCase(typeof row==='string'&&/^[#PCO-]{7}$/.test(row),'shape_'+i+'_'+j,
        title+'row '+(j+1)+' must be exactly 7 cells using # - P C O.');
      requireCase((j===0||j===6)?row==='#######':row[0]==='#'&&row[6]==='#',
        'border_'+i,title+'surround all outer edges with walls.');
    });
    const text=rows.join(''), n=i<2?1:2;
    for(const c of 'PCO'){
      const count=text.split(c).length-1, want=c==='P'?1:n;
      requireCase(count===want,'count_'+i+'_'+c,title+'expected '+want+' '+c+' cells but found '+count+'.');
    }
    requireCase(!seen.has(text),'duplicate_'+i,title+'each level must be distinct.');
    seen.add(text);
    const solution=solve(rows);
    requireCase(solution,'unsolvable_'+i,title+'no sequence of legal moves reaches all goals. Leave free tiles behind crates to push them. Avoid corner crates and blocked approaches.');
    return solution;
  });
}
function same(a,b) {
  const sorted=v=>Array.isArray(v)?JSON.stringify(v.slice().sort((x,y)=>x-y)):null;
  return !!a && a.player===b.player && a.moves===b.moves && a.won===b.won &&
    ['crates','walls','pads'].every(k=>sorted(a[k])===sorted(b[k]));
}
const mini=['#######','#-----#','#-P-C-#','#-----#','#---O-#','#-----#','#######'];
async function rules(frame){
  const cases=[
    [mini,['left','left','up','up','right','right','right','down','down','down','left']],
    [['#######','#PCCOO#','#-----#','#-----#','#-----#','#-----#','#######'],['right','down','left','up','bad']],
    [['#######','#-----#','#PCO--#','#-CO--#','#-----#','#-----#','#######'],['right','left','down','right','up']],
    [['#######','#--O--#','#-----#','#--C--#','#--P--#','#-----#','#######'],['up','up','left']],
    [['#######','#P-C--#','#----O#','#-----#','#-----#','#-----#','#######'],['right','right','right','right']]
  ];
  for(let i=0;i<cases.length;i++){
    const [rows,dirs]=cases[i];
    const values=await frame.evaluate(([rows,dirs])=>{
      let s=loadLevel(rows);
      const out=[{s:structuredClone(s)}];
      for(const dir of dirs){
        const before=JSON.stringify(s),next=move(s,dir);
        out.push({s:structuredClone(next),changed:before!==JSON.stringify(s),identity:s===next});
        s=next;
      }
      return out;
    },cases[i]);
    let s=initial(rows);
    requireCase(same(values[0].s,s),'initial','loadLevel must map all tiles to zero-based y*7+x and initialize moves/ won.');
    dirs.forEach((dir,j)=>{
      const next=oracle(s,dir), actual=values[j+1], code='rules_'+i+'_'+j;
      requireCase(!actual.changed,'mutation','move modified its input. Copy state and crates before pushing.');
      requireCase((s===next)===actual.identity,code+'_identity','From player '+s.player+' with crates ['+s.crates.join(',')+'] and won='+s.won+
          ', direction '+dir+' should '+(s===next?'return the identical input object unchanged':'return a new state')+
          '. The returned object was '+(actual.identity?'identical.':'different.'));
      requireCase(same(actual.s,next),code,'At player '+s.player+' moving '+dir+' expected player '+next.player+
        ', crates '+next.crates.join(',')+', moves '+next.moves+' and won '+next.won+'. Keep walls and pads intact.');
      s=next;
    });
  }
}
async function play(frame,ui) {
  const bank=await frame.evaluate(()=>levels()), paths=levelChecks(bank);
  let level=0, s=initial(bank[0]), history=[];
  if(!ui)await frame.evaluate(()=>{window.trialSession=createGame();});
  async function check(action) {
    if(!ui) {
      const actual=await frame.evaluate(()=>({s:trialSession.state,level:trialSession.level}));
      requireCase(same(actual.s,s)&&actual.level===level,'session_'+action,
        'After '+action+' expected level index '+level+', moves '+s.moves+', player '+s.player+
        ', won '+s.won+'. Use live state properties and store only legal moves in history.');
      return;
    }
    const v=await frame.evaluate(()=>{
      const id=k=>document.getElementById(k);
      return {moves:id('moves').textContent.trim(),level:id('level').textContent.trim(),
        hidden:id('next').hidden,status:id('status').textContent.toLowerCase(),
        tiles:Array.from(id('board').children,e=>Array.from(e.classList))};
    });
    requireCase(v.tiles.length===49,'tile_count','Render all 49 tiles directly under #board on load and after every action.');
    requireCase(v.moves===String(s.moves)&&v.level===String(level+1),'counters_'+action,
      'After '+action+' #moves must read '+s.moves+' and #level '+(level+1)+' as digits only.');
    requireCase(v.hidden===!s.won&&(!s.won||v.status.includes('sector clear')),'win_ui',
      'Use #next.hidden = !state.won and show Sector clear in #status on victory.');
    for(let i=0;i<49;i++){
      for(const [k,on] of Object.entries({tile:true,wall:s.walls.includes(i),floor:!s.walls.includes(i),
        player:s.player===i,pad:s.pads.includes(i),crate:s.crates.includes(i)})){
        requireCase(v.tiles[i].includes(k)===on,'tile_'+k,
          'After '+action+', cell '+i+' should '+(on?'have':'lack')+' class '+k+'. Render row-major including covered pads.');
      }
    }
  }
  async function act(action,key=''){
    if(ui)await frame.evaluate(([a,k])=>{
      if(!k)document.getElementById(a).click();
      else {
        const code=k.length===1?'Key'+k.toUpperCase():k;
        document.dispatchEvent(new KeyboardEvent('keydown',{key:k,code,bubbles:true,cancelable:true}));
        document.dispatchEvent(new KeyboardEvent('keyup',{key:k,code,bubbles:true}));
      }
    },[action,key]);
    else await frame.evaluate(a=>{
      if(['undo','restart','next'].includes(a))trialSession[a]();
      else trialSession.step(a);
    },action);
    if(action==='restart'){s=initial(bank[level]);history=[];}
    else if(action==='undo'){s=history.pop()||s;}
    else if(action==='next'){if(s.won){level=(level+1)%4;s=initial(bank[level]);history=[];}}
    else {const n=oracle(s,action);if(s!==n)history.push(s);s=n;}
    await check(key||action);
  }
  await check('load');
  await act('undo');await act('next');
  const dir=paths[0][0];
  await act(dir);await act('undo','z');await act(dir);await act('restart','r');await act('undo');
  for(let i=0;i<4;i++){
    const path=paths[i];
    for(const d of path)await act(d,i===1?'Arrow'+d[0].toUpperCase()+d.slice(1):
      i===2?({up:'w',down:'s',left:'a',right:'d'})[d]:'');
    await act('up');await act('undo');await act(path.at(-1));
    await act('next',i===3?'Enter':'');await act('undo');
  }
}
module.exports={initial,oracle,levelChecks,rules,play,requireCase,fail};
