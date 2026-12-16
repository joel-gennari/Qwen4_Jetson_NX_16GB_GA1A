(function () {
  var game = createGame();

  function render() {
    var board = document.getElementById('board');
    var state = game.state;
    var i, pos, div, cls;

    for (i = 0; i < 49; i++) {
      pos = i;
      div = board.children[i];
      cls = 'tile';
      if (state.walls.indexOf(pos) !== -1) {
        cls += ' wall';
      } else {
        cls += ' floor';
      }
      if (state.pads.indexOf(pos) !== -1) {
        cls += ' pad';
      }
      if (state.crates.indexOf(pos) !== -1) {
        cls += ' crate';
      }
      if (pos === state.player) {
        cls += ' player';
      }
      div.className = cls;
    }

    document.getElementById('level').textContent = game.level + 1;
    document.getElementById('moves').textContent = state.moves;
    document.getElementById('next').hidden = !state.won;

    var statusEl = document.getElementById('status');
    if (state.won) {
      statusEl.textContent = 'Sector clear';
    } else {
      statusEl.textContent = 'Push crates onto the rings.';
    }
  }

  function handleDir(dir) {
    game.step(dir);
    render();
  }

  document.getElementById('up').addEventListener('click', function () {
    handleDir('up');
  });
  document.getElementById('down').addEventListener('click', function () {
    handleDir('down');
  });
  document.getElementById('left').addEventListener('click', function () {
    handleDir('left');
  });
  document.getElementById('right').addEventListener('click', function () {
    handleDir('right');
  });

  document.getElementById('undo').addEventListener('click', function () {
    game.undo();
    render();
  });

  document.getElementById('restart').addEventListener('click', function () {
    game.restart();
    render();
  });

  document.getElementById('next').addEventListener('click', function () {
    game.next();
    render();
  });

  document.addEventListener('keydown', function (e) {
    var dir = null;
    if (e.key === 'ArrowUp' || e.key === 'w' || e.key === 'W') {
      dir = 'up';
    } else if (e.key === 'ArrowDown' || e.key === 's' || e.key === 'S') {
      dir = 'down';
    } else if (e.key === 'ArrowLeft' || e.key === 'a' || e.key === 'A') {
      dir = 'left';
    } else if (e.key === 'ArrowRight' || e.key === 'd' || e.key === 'D') {
      dir = 'right';
    }

    if (dir !== null) {
      e.preventDefault();
      handleDir(dir);
      return;
    }

    if (e.key === 'z' || e.key === 'Z') {
      game.undo();
      render();
      return;
    }

    if (e.key === 'r' || e.key === 'R') {
      game.restart();
      render();
      return;
    }

    if (e.key === 'Enter') {
      if (game.state.won) {
        game.next();
        render();
      }
      return;
    }

    if (e.key === 'ArrowUp' || e.key === 'ArrowDown' ||
        e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault();
    }
  });

  var board = document.getElementById('board');
  for (var i = 0; i < 49; i++) {
    var div = document.createElement('div');
    board.appendChild(div);
  }

  render();
})();
