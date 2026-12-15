"""Original offline game. Only the synthetic scaffold may be replaced."""
GOAL = ('Make Arcfall, an original fast, low-detail first-person HTML arena game. '
        'Chase floating sentries, tag twelve before they drain your shield, dodge behind '
        'cover and restart. Offline, one player. Implement only the current file.')
RULES = ['Classic scripts in one browser page. Use global function declarations, no imports or exports.',
         'No dependencies, remote resources, storage, dynamic code, markup fences or prose. '
         'JavaScript modules only implement requested functions. No rendering.']
TASKS = [
    ('level.js', [], 'Implement function solid(x,y) returning true if the tile containing the point is blocked. '
     'Floor both coordinates, read const MAP array of strings in this file, row y column x. '
     'Only . is open. Out of bounds is blocked. Preserve the map exactly.', ['function solid','const MAP']),
    ('rules.js', [], 'Implement function fresh() returning a new object with x=8.5, y=13.5, angle=-Math.PI/2, '
     'hp=100, score=0, cooldown=0, hurt=0, time=0, state="play". Implement function resolveRound(p) '
     'mutating p.state to "won" at score >= 12, else "lost" at hp <= 0. No other changes.',
     ['function fresh','function resolveRound']),
    ('ray.js', ['level.js'], 'Implement function cast(x,y,dx,dy) with grid DDA using the level collision API. '
     'From an open cell return {t,side,cellX,cellY} on the first blocked cell. Point at hit is origin + t * direction. '
     'Do not normalize. side=0 when crossing a vertical boundary, 1 for horizontal. Handle zero components. '
     'Limit 64 iterations and return t=99 on miss.', ['function cast','solid(', 'cellX','cellY']),
    ('motion.js', ['level.js','rules.js'], 'Implement function move(p,forward,strafe,dt) using player state and level collision definitions. '
     'Inputs -1 to 1, positive strafe means right. x increases east, y south, angle in radians clockwise from east. '
     'Limit combined speed to 4.6 tiles/sec. Slide along walls by testing axes separately against four corners '
     'of radius 0.20. Only update p.x,p.y. dt seconds <=0.033.', ['function move','solid(']),
    ('target.js', ['ray.js','rules.js'], 'Implement function pick(p,bots) using player state and wall ray API. '
     'Each bot has x,y. Return nearest visible bot object within 0.33 tiles perpendicular to the forward ray '
     'and strictly in front. Check line of sight toward its center. Never select a bot behind a wall. '
     'Return null if none. No mutation.', ['function pick','cast(', 'null']),
    ('swarm.js', ['level.js','rules.js'], 'Implement function advance(p,bots,dt) for chasing sentries using player state and level collision. '
     'Each bot has x,y,delay. Move at 1.1 tiles/second towards player, slide separately along x and y with radius .18. '
     'Decrease delay by dt. When closer than .75 tiles and delay<=0, reduce player hp by 12 (floor 0), '
     'set hurt to .28 and reset bot delay to 1.1. Stop moving within .48. No other effects.', ['function advance','solid(', 'delay']),
    ('pulse.js', ['target.js','rules.js'], 'Implement function pulse(p,bots) using target selection and player rules. '
     'If cooldown positive or state not play return null. Set cooldown to 0.19 even on a miss. '
     'On hit remove selected bot from array, increment score by one and apply round outcome. '
     'Return the removed bot or null on miss.', ['function pulse','pick(', 'resolveRound(']),
    ('keys.js', [], 'Implement function controls(canvas) returning object {keys,dx,held} where keys is a Set of '
     'currently pressed KeyboardEvent.code strings, dx is accumulated horizontal movementX while pointer locked, '
     'held boolean for left mouse down on canvas until window mouseup. Window blur clears everything. '
     'Register handlers only in this function, no pointer lock request.', ['function controls','movementX','blur']),
    ('index.html', [], 'Write complete standalone HTML5 page, title Arcfall, viewport, link local style.css. '
     'Body contains canvas id="arena" and deferred classic local scripts in this order: '
     'level.js rules.js ray.js motion.js target.js swarm.js pulse.js keys.js render.js game.js. '
     'No inline styles, code, external assets or other elements.', ['<canvas','arena','style.css','render.js','game.js','</html>'])
]


def plan():
    steps = []
    for target, reads, work, checks in TASKS:
        name = target.split('.')[0]
        steps.append(dict(id=name, target=target, reads=reads, work=work,
                          needs=[path.split('.')[0] for path in reads],
                          checks=[dict(id=f'{name}_{i}', path=target, contains=s)
                                  for i, s in enumerate(checks)]))
    return dict(goal=GOAL, rules=RULES, steps=steps, max_tokens=3072, thinking=512,
                max_attempts=14, max_retries=1,
                integration=[step['checks'][0] for step in steps])


def scaffold(root):
    root.mkdir(mode=0o700)
    for name, *_ in TASKS:
        (root/name).write_text('\n')
    rows = ['#################',
            '#...............#',
            '#..##.......##..#',
            '#..##.......##..#',
            '#......###......#',
            '#...............#',
            '#.##..#...#..##.#',
            '#.....#...#.....#',
            '#...............#',
            '#...##.....##...#',
            '#...##.....##...#',
            '#.......#.......#',
            '#.##.........##.#',
            '#...............#',
            '#################']
    (root/'level.js').write_text('const MAP = [\n'+',\n'.join('  "' + row + '"' for row in rows)+'\n];\n')
