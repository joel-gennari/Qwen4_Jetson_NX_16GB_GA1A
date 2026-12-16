function loadLevel(rows) {
  var player = -1;
  var walls = [];
  var crates = [];
  var pads = [];
  for (var y = 0; y < rows.length; y++) {
    for (var x = 0; x < rows[y].length; x++) {
      var pos = y * 7 + x;
      var ch = rows[y][x];
      if (ch === '#') walls.push(pos);
      else if (ch === 'P') player = pos;
      else if (ch === 'C') crates.push(pos);
      else if (ch === 'O') pads.push(pos);
    }
  }
  return {
    player: player,
    walls: walls,
    crates: crates,
    pads: pads,
    moves: 0,
    won: false
  };
}

function move(s, dir) {
  if (s.won) return s;
  var dx = 0;
  var dy = 0;
  if (dir === 'up') dy = -1;
  else if (dir === 'down') dy = 1;
  else if (dir === 'left') dx = -1;
  else if (dir === 'right') dx = 1;
  else return s;

  var target = s.player + dy * 7 + dx;
  if (target < 0 || target >= 49) return s;
  if (s.walls.indexOf(target) !== -1) return s;

  var ci = s.crates.indexOf(target);
  var newCrates = s.crates.slice();
  if (ci !== -1) {
    var dest = target + dy * 7 + dx;
    if (dest < 0 || dest >= 49) return s;
    if (s.walls.indexOf(dest) !== -1) return s;
    if (newCrates.indexOf(dest) !== -1) return s;
    newCrates[ci] = dest;
  }

  var newState = {
    player: target,
    walls: s.walls.slice(),
    crates: newCrates,
    pads: s.pads.slice(),
    moves: s.moves + 1,
    won: false
  };

  for (var i = 0; i < newState.crates.length; i++) {
    if (newState.pads.indexOf(newState.crates[i]) === -1) {
      newState.won = false;
      break;
    }
    newState.won = true;
  }

  return newState;
}
