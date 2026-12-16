function createGame() {
  var allLevels = levels();
  var currentLevel = 0;
  var currentState = loadLevel(allLevels[0]);
  var history = [];

  function step(dir) {
    if (currentState.won) return;
    var newState = move(currentState, dir);
    if (newState === currentState) return;
    history.push({
      player: currentState.player,
      walls: currentState.walls.slice(),
      crates: currentState.crates.slice(),
      pads: currentState.pads.slice(),
      moves: currentState.moves,
      won: currentState.won
    });
    currentState = newState;
  }

  function undo() {
    if (history.length === 0) return;
    var prev = history.pop();
    currentState = {
      player: prev.player,
      walls: prev.walls.slice(),
      crates: prev.crates.slice(),
      pads: prev.pads.slice(),
      moves: prev.moves,
      won: prev.won
    };
  }

  function restart() {
    currentState = loadLevel(allLevels[currentLevel]);
    history = [];
  }

  function next() {
    if (!currentState.won) return;
    currentLevel = (currentLevel + 1) % allLevels.length;
    currentState = loadLevel(allLevels[currentLevel]);
    history = [];
  }

  var game = {
    level: currentLevel,
    state: currentState,
    step: step,
    undo: undo,
    restart: restart,
    next: next
  };

  Object.defineProperty(game, 'level', {
    get: function() { return currentLevel; },
    set: function(v) { currentLevel = v; }
  });

  Object.defineProperty(game, 'state', {
    get: function() { return currentState; },
    set: function(v) { currentState = v; }
  });

  return game;
}
