"""Public brief and interfaces. No implementations, answer keys or solution paths."""
GOAL = ('Create Lunar Freight, an original offline browser puzzle game. Guide a little white lunar rover '
        'around a cargo depot to push orange cargo crates onto turquoise docking rings. '
        'Finish four different sectors. Build a polished playable game starting immediately at sector 1.')
RULES = [
    'Write the complete current file only. No filename line, Markdown or explanations. '
    'The project starts with empty files. Other files are separate steps.',
    'Use plain HTML, CSS and classic JavaScript, no modules, imports, external resources, links, storage, '
    'network, dynamic evaluation, dialogs, timers, inline handlers or HTML scripts with inline code. '
    'No canvas. No emoji. Work offline from a local file.',
    'Use function declarations for public APIs. Follow every interface exactly. '
    'When diagnostics are present, return the full corrected source, preserving all working behavior.'
]
STEPS = [
    ('levels', 'levels.js', [],
     'Write a global function levels() returning an array of four unique playable levels. Each level is '
     'an array of 7 strings of length 7. Use only # for walls, - for floor, P for one player, C for a '
     'crate, O for a goal. Solid # on all outer edges. Levels 1 and 2 each have one C and one O. '
     'Levels 3 and 4 each have two C and two O. All crates must be pushable onto goals. '
     'Ensure room to stand behind crates. No pulling or pushing two at once. Use open space, '
     'start simple, vary positions and add interior obstacles carefully. No other code.', 'levels'),
    ('rules', 'rules.js', [],
     'Provide global functions loadLevel(rows) and move(s,dir). rows is 7 strings each length 7 '
     'with # wall, - floor, P player, C crate and O goal. Return a plain state object with player '
     '(number), walls, crates and pads (arrays of numbers), moves (initially 0), won (initially false). '
     'Every tile position is a single integer y*7+x, zero-based. move returns a NEW state after a legal '
     'move, never modifying its input. dir is up, down, left or right. Move one cell, pushing a single '
     'crate only into a free tile. Walk on pads freely. Increment moves on legal movement only. '
     'Win when every crate is on a pad. Block walls, chain pushes, unknown directions and moves '
     'after a win by returning the same state unchanged. No DOM or other code.', 'move'),
    ('session', 'session.js', ['levels', 'rules'],
     'Write function createGame() returning an object with live properties level (zero-based number) and '
     'state (current loadLevel state), and methods step(dir), undo(), restart(), next(). Start at level 0. '
     'Use levels(), loadLevel and move. A valid step saves prior state for undo. Illegal steps add no '
     'history. Undo works even after victory. Restart reloads this same level clearing history. '
     'Next only after victory, wrap from index 3 to 0, clear history. Empty undo does nothing. No DOM.', 'createGame'),
    ('page', 'index.html', [],
     'Write the HTML5 page with viewport, title and local <link rel="stylesheet" href="style.css">. '
     'Use only semantic text, layout tags, spans and buttons. A compact branded header with h1 Lunar Freight '
     'and one short instruction. Provide #level and #moves spans for numeric values with labels Sector and Moves. '
     'An initially empty #board div. A #status message. Real buttons #undo, #restart and #next (initially hidden), '
     'and four touch buttons #up #down #left #right with arrow glyphs in a D-pad. '
     'Include a concise keyboard hint (arrows or WASD, Z undo, R restart). '
     'At end of body include four separate classic script tags with src levels.js, rules.js, session.js, app.js '
     'in this exact order. No inline styles or script contents. No placeholder game art.', '<'),
    ('app', 'app.js', ['levels','session','page','rules'],
     'Write the DOM controller, start immediately at the end of body. Use createGame() and render on every '
     'action. Render #board with exactly 49 direct div children in row-major order. Each child has class tile '
     'and one of wall or floor. Also add class pad on every pad even when occupied, crate on crates, player '
     'on the rover tile. CSS draws the pieces. #level textContent is just level+1, #moves just state.moves. '
     'Set #next.hidden to !state.won. #status contains "Sector clear" after winning, otherwise a short '
     'play hint. Buttons by id: up/down/left/right step, undo, restart, next. Keyboard arrows or WASD move, '
     'Z undo, R restart and Enter next. Prevent scrolling for gameplay keys. No timers or additional markup.', 'createGame'),
    ('theme', 'style.css', ['page','app','levels','session','rules'],
     'Style the entire game beautifully with CSS. Premium retro sci-fi arcade look. Midnight navy starfield '
     'background with a muted large crescent planet or orbital arcs at the side. Compact, bold typography, '
     'orange and mint accents. Center the interface. Make the 7x7 board the hero, square with a subtle gap '
     'and inset framed edges. Use CSS grid. Distinct steel beveled .tile.wall blocks with rivets, dark .tile.floor, '
     'glowing turquoise .tile.pad rings, vivid solid orange beveled .tile.crate with diagonal straps and '
     'contrasting .tile.player white rover with navy visor and cyan lights. Use pseudo-elements, no images. '
     'Indicate docked crates in turquoise. Legible buttons, hover, focus, D-pad. [hidden] must stay hidden. '
     'Make the board fully visible without scrolling on 1280x800 and 390x844. Aim for board size 52vmin '
     'desktop, 88vw portrait. Keep header and controls compact and avoid overlap.', '{')
]


def plan():
    steps = []
    for key, path, needs, work, marker in STEPS:
        steps.append(dict(id=key, target=path, needs=needs, reads='dependencies', verify=key,
                          source_only=True, work=work, checks=[dict(id=key, path=path, contains=marker)]))
    return dict(goal=GOAL, rules=RULES, steps=steps, integration=[s['checks'][0] for s in steps],
                max_attempts=24, max_retries=4, thinking=512, max_tokens=5120)
