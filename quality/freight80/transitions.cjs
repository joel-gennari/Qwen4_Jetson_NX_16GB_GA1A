// Holdout for the reviewed release. Visit every reachable board position once,
// ignoring the number of moves taken to reach it. Never used for model feedback.
async function transitions(page) {
  return page.evaluate(()=>{
    function verify(condition){if(!condition)throw Error('Illegal transition or state mutation');}
    const counts={positions:0,actions:0,blocked:0,pushes:0,clears:0};
    for(const rows of levels()){
      const flat=rows.join('');
      const cells=ch=>[...flat].flatMap((v,i)=>v===ch?[i]:[]);
      const sorted=a=>a.slice().sort((a,b)=>a-b).join(',');
      const todo=[loadLevel(rows)], visited=new Set();
      const pads=sorted(cells('O'));
      verify(todo[0].player===flat.indexOf('P') && sorted(todo[0].crates)===sorted(cells('C')));
      for(let i=0;i<todo.length;i++){
        const s=todo[i];
        const id=s.player+'/'+sorted(s.crates);
        if(visited.has(id))continue;
        visited.add(id);counts.positions++;
        verify(sorted(s.walls)===sorted(cells('#')) && sorted(s.pads)===pads);
        const before=JSON.stringify(s);
        for(const [dir,n] of [['up',-7],['down',7],['left',-1],['right',1]]){
          const dest=s.player+n, after=dest+n;
          const crates=new Set(s.crates);
          const pushing=crates.has(dest);
          const blocked=s.won||flat[dest]==='#'||(pushing&&(flat[after]==='#'||crates.has(after)));
          const output=move(s,dir);
          counts.actions++;
          verify(before===JSON.stringify(s));
          if(blocked){verify(output===s);counts.blocked++;continue;}
          if(pushing){crates.delete(dest);crates.add(after);counts.pushes++;}
          verify(output.player===dest && output.moves===s.moves+1 &&
                 sorted(output.crates)===sorted([...crates]) && output.won===(sorted([...crates])===pads));
          if(output.won)counts.clears++;
          todo.push(output);
        }
      }
    }
    return counts;
  });
}
module.exports=transitions;
