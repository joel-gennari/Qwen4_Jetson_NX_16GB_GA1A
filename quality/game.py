"""Two original puzzle-game tasks. Inputs and expected results are JSON-safe."""

TASKS = [
    (
        'crystal_steps',
        """Write a single Python function crystal_steps(grid) returning the minimum number of moves to collect every crystal and finish on E, or -1 if impossible.
The grid is a nonempty rectangular list of strings with exactly one start S and exit E. Each move costs one and steps up, down, left or right within the grid. A dot is floor and # is a wall.
One shared switch bit starts at 0. Stepping onto any ! flips it every time, even on a revisit. A 0 or 1 is a gate that can be entered only when the bit equals its digit. Each * is a separate crystal, at most four in total. Collect it automatically on entry and keep it permanently. You may cross E early and revisit any walkable tile, including S. With no crystals, simply reach E.
Use only basic Python and builtins. No imports, globals, classes, extra functions, exceptions, tests or prose. Return the function as plain Python code.""",
        [
            ((['SE'],), 1),
            ((['S1E'],), -1),
            ((['S0E'],), 2),
            ((['S!1E'],), 3),
            ((['S!0E'],), 5),
            ((['S.1E', '#!##'],), 5),
            ((['S.E*'],), 4),
            ((['*S.E*'],), 6),
            ((['S.E', '###', '..*'],), -1),
            ((['S!1!0*E'],), 6),
            ((['S.0E', '.!##', '*1.*'],), 13),
            ((['*..*', '.S.E', '*..*'],), 10),
        ],
    ),
    (
        'resolve_tick',
        """Write a single Python function resolve_tick(height, width, positions, moves) that returns a new list of [row, column] pairs in player order after one simultaneous movement tick.
The board has positive dimensions, zero-based coordinates and no walls. Initial positions are distinct in-bounds [row, column] lists. The string moves has one character per player. U and D change row by -1 and +1, L and R change column by -1 and +1, and . means stay.
Each player proposes one step from their original cell. A step off the board counts as staying. If multiple players propose the same destination, including any stayers, all of them stay. A direct two-player swap is also forbidden, so both stay. If a player tries to enter the starting cell of anyone now staying, that player must stay too. Apply this last rule until stable. Never retry cancelled moves. All remaining moves happen together, including longer cycles and chains ending in empty cells.
Do not modify inputs. Use only basic Python and builtins. No imports, globals, classes, extra functions, exceptions, tests or prose. Return the function as plain Python code.""",
        [
            ((2, 3, [], ''), []),
            ((1, 1, [[0, 0]], 'U'), [[0, 0]]),
            ((2, 4, [[1, 0], [1, 1], [1, 2]], 'RRR'), [[1, 1], [1, 2], [1, 3]]),
            ((1, 4, [[0, 0], [0, 1], [0, 2], [0, 3]], 'RRRR'), [[0, 0], [0, 1], [0, 2], [0, 3]]),
            ((1, 2, [[0, 0], [0, 1]], 'RL'), [[0, 0], [0, 1]]),
            ((2, 2, [[0, 0], [0, 1], [1, 1], [1, 0]], 'RDLU'), [[0, 1], [1, 1], [1, 0], [0, 0]]),
            ((3, 3, [[1, 0], [1, 2], [0, 1]], 'RLD'), [[1, 0], [1, 2], [0, 1]]),
            ((3, 2, [[2, 0], [1, 0], [0, 0], [0, 1]], 'UU.D'), [[2, 0], [1, 0], [0, 0], [1, 1]]),
            ((2, 6, [[0, 4], [0, 1], [0, 0], [0, 2], [1, 5]], 'LRRRL'), [[0, 4], [0, 1], [0, 0], [0, 2], [1, 4]]),
            ((2, 3, [[0, 0], [0, 1], [1, 1], [1, 0], [1, 2]], 'RDLUL'), [[0, 0], [0, 1], [1, 1], [1, 0], [1, 2]]),
        ],
    ),
]
