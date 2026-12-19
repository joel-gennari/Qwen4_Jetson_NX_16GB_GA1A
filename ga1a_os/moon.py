"""Moon Duel. Fixed-step arcade physics in an inline terminal panel."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from dataclasses import dataclass
import json
import os
from pathlib import Path
import pkgutil
import random
import select
import shlex
import subprocess
import sys
import time

from ga1a_os.moon_pilot import MOVES


WIDTH, HEIGHT, LIVES = 80, 18, 5  # Two vertical lanes per terminal row.
MIN_COLS, MIN_ROWS = 55, 15
SPAWN, MAX_ADVANCE, MAX_RETREAT = 6, 10, 2
STEP = 1 / 60
LOW, MIDDLE, HIGH = 0, 2, 6
FLIGHT = 2.5
FLIGHT_TICKS = round(FLIGHT / STEP)
SPEED = (WIDTH - 2*SPAWN - 3 - 2) / FLIGHT  # Muzzle to the edge of the opposite suit at spawn.
FIRE_TICKS = (78, 63, 51, 42, 36)
SLIDE_TICKS = (36, 34, 32, 30, 28)
SLIDE_DISTANCE = MAX_ADVANCE / 2
LANDING_BUFFER = 9 * STEP
LEVEL_TICKS = round(12 / STEP)
RESPAWN = 1.05
CYAN, BLUE, SKY, INK, RED, PINK, GOLD = 87, 69, 117, 24, 203, 217, 221
ARROWS = {'A':'w', 'C':'d', 'D':'a'}


@dataclass
class Suit:
    side: int
    advance: float = 0
    run: float = 0
    jump: float = 0
    slide: int = 0
    slide_duration: int = 0
    slide_queued: bool = False
    slide_dir: int = 1
    hit: bool = False
    flash: float = 0

    @property
    def x(self):
        return self.home + self.side*self.advance

    @property
    def home(self):
        return SPAWN if self.side == 1 else WIDTH-SPAWN

    @property
    def edge(self):
        return self.home + self.side*MAX_ADVANCE

    @property
    def y(self):
        return round(5 * 4 * self.jump * (1 - self.jump))

    @property
    def height(self):
        return 1 if self.slide else 4

    @property
    def lane(self):
        return LOW if self.slide else HIGH if self.jump else MIDDLE

    @property
    def at_limit(self):
        if self.advance >= MAX_ADVANCE - 1e-9:
            return 1
        if self.advance <= -MAX_RETREAT + 1e-9:
            return -1
        return 0

    def act(self, key, level=1):
        if key == 'w' and not self.jump:
            if self.slide:
                self.run = .26  # Carry the slide direction into takeoff.
            self.slide = 0
            self.slide_queued = False
            self.jump = 1
            return 'jump'
        if key in ('a','d'):
            direction = 1 if key == 'd' else -1
            if self.slide and direction == self.slide_dir:
                return  # Holding the movement key must not break the slide.
            if direction != self.slide_dir:
                self.slide = 0
                self.slide_queued = False
            self.slide_dir = direction
            self.run = .26
        elif key == ' ':
            if self.at_limit == self.slide_dir or self.jump > LANDING_BUFFER:
                return
            if self.slide or self.jump:
                self.slide_queued = True  # Coalesce terminal repeats into one tap.
                return
            self.slide = self.slide_duration = SLIDE_TICKS[level-1]
            self.run = 0
            return 'slide'

    def tick(self):
        travel = 9 * STEP * self.slide_dir if self.run else 0
        if self.slide:
            # Sample the middle of each tick so easing always sums to one slide.
            remaining = (self.slide - .5) / self.slide_duration
            travel = self.slide_dir * SLIDE_DISTANCE * (.5 + remaining) / self.slide_duration
            self.slide -= 1
        self.advance = max(-MAX_RETREAT, min(MAX_ADVANCE, self.advance + travel))
        for key in ('run','jump','flash'):
            setattr(self, key, max(0, getattr(self, key) - STEP))


@dataclass
class Bolt:
    x: float
    y: int
    side: int


class Match:
    def __init__(self, rng=None, sound=None):
        self.sound = sound
        self.rng = rng or random.Random()
        self.score = 0
        self.lives = LIVES
        self.ticks = self.hold = 0
        self.reset()

    def reset(self, direction=1):
        self.blue, self.red = Suit(1, slide_dir=direction), Suit(-1)
        self.bolts, self.sparks, self.shards = [], [], []
        self.shot_at = None
        self.message = ''

    @property
    def clock(self):
        return self.ticks * STEP

    @property
    def level(self):
        return min(len(FIRE_TICKS), 1 + self.ticks // LEVEL_TICKS)

    @property
    def shot_due(self):
        if self.shot_at is None:
            return 0
        level = self.level
        fire = self.shot_at + FIRE_TICKS[level-1]
        # An upgrade can shorten the interval before the next pair.
        if level < len(FIRE_TICKS) and fire >= level * LEVEL_TICKS:
            fire = max(level * LEVEL_TICKS, self.shot_at + FIRE_TICKS[level])
        return max(0, fire - self.ticks)

    def pulse(self, suit):
        if self.sound:
            self.sound('blue' if suit.side == 1 else 'red')
        suit.flash = .09
        self.bolts.append(Bolt(suit.x + 3 * suit.side, suit.lane, suit.side))

    def action(self, key):
        if self.hold or not self.lives:
            return
        self.move(self.blue, key)

    def move(self, suit, key):
        cue = suit.act(key, self.level)
        if cue and self.sound:
            self.sound(cue)

    def clashes(self):
        # Sweep both paths across the tick. Resolve the closest pair first so
        # a single shot cannot erase a whole volley or pass between frames.
        pairs = []
        for i, blue in enumerate(self.bolts):
            if blue.side != 1:
                continue
            for j, red in enumerate(self.bolts):
                if red.side == -1 and red.y == blue.y:
                    gap = red.x - blue.x
                    if 0 <= gap <= 2 * SPEED * STEP + 1e-9:
                        pairs.append((gap, i, j))
        if not pairs:
            return
        spent = set()
        for gap, i, j in sorted(pairs):
            if i in spent or j in spent:
                continue
            spent.update((i,j))
            bolt = self.bolts[i]
            x = bolt.x + gap / 2
            for side, hue in ((-1,CYAN),(1,RED)):
                for vx,vy in ((8,5),(4,10),(-4,2)):
                    self.sparks.append((x,bolt.y,side*vx,vy,.32,hue))
        self.bolts = [b for i,b in enumerate(self.bolts) if i not in spent]

    def forecast(self, delay):
        """Predict one full flight assuming neither player presses another key."""
        # Run the same shots, collisions and movement on the copy only.
        future = deepcopy(self, {id(self.sound): None})
        reply_tick = round(min(.9, delay) / STEP)
        state = future.state() if not reply_tick else None
        for tick in range(1, FLIGHT_TICKS+1):
            impact = future.tick()
            if future.hold:
                # Discard the actual reply if a point settles before it arrives.
                # A new player input can still invalidate the predicted point.
                if state is None:
                    return self.state()
                if impact is not None:
                    state[1] = impact
                    state[4] = tick - reply_tick
                return state
            if tick == reply_tick:
                state = future.state()
        return state

    def state(self):
        # Forecast fills in the lane of an actual impact, if one survives.
        return [self.blue.lane, -1, self.red.at_limit, self.shot_due, -1]

    def combo(self, move):
        # Each move is a short sequence of the same keys the human uses.
        for key in {'S':'d ', 'B':'a ', 'J':'w', 'R':'a', 'A':'d'}[move]:
            self.move(self.red, key)

    def explode(self, suit):
        suit.hit = True
        shade = CYAN if suit.side == 1 else RED
        # Scatter the actual dots of the current pose, including mid-jump hits.
        for j, row in enumerate(reversed(sprite(suit, self.clock))):
            for i, glyph in enumerate(row):
                if glyph == ' ':
                    continue
                for mask in (0x47, 0xb8):
                    bits = (ord(glyph)-0x2800) & mask
                    if bits:
                        vx = (i-1.5)*6 + self.rng.uniform(-5,5)
                        vy = self.rng.uniform(4,15) + 4*j
                        self.shards.append((suit.x, suit.y//2+j, i-2, vx, vy, chr(0x2800+bits), shade))

    def tick(self):
        self.sparks = [(x+vx*STEP,y+vy*STEP,vx,vy-19*STEP,t-STEP,hue)
                       for x,y,vx,vy,t,hue in self.sparks if t > STEP]
        if self.hold:
            self.hold = max(0, self.hold - STEP)
            if not self.hold and self.lives:
                self.reset(self.blue.slide_dir)
            return
        if not self.lives:
            return
        if not self.shot_due:
            self.shot_at = self.ticks
            self.pulse(self.blue)
            self.pulse(self.red)
        self.ticks += 1
        for suit in (self.blue,self.red):
            suit.tick()
            if suit.slide_queued and not (suit.slide or suit.jump):
                # Recheck the ledge and level before collision detection.
                suit.slide_queued = False
                self.move(suit,' ')
        self.clashes()
        blue_hit = False
        red_impact = None
        for bolt in self.bolts[:]:
            bolt.x += bolt.side * STEP * SPEED
            target = self.red if bolt.side == 1 else self.blue
            if abs(bolt.x-target.x) <= 2 + 1e-9 and target.y <= bolt.y < target.y+target.height:
                if bolt.side == 1:
                    red_impact = bolt.y
                else:
                    blue_hit = True
            elif 0 < bolt.x < WIDTH:
                continue
            self.bolts.remove(bolt)
        # One point or life per suit per tick, even if several pulses connect.
        if red_impact is not None or blue_hit:
            self.hold = RESPAWN
            self.bolts.clear()
            if red_impact is not None:
                self.explode(self.red)
            if blue_hit:
                self.explode(self.blue)
            if self.sound:
                self.sound('impact')
            self.score += int(red_impact is not None)
            self.lives -= int(blue_hit)
            self.message = '+1 POINT' if red_impact is not None else ''
            if blue_hit:
                self.message += ('  ·  ' if self.message else '') + 'LIFE LOST'
        return red_impact


# Fixed cell sprites. The visor and suit pack swap sides on the far player.
TITLE = ('█▄ ▄█ ▄▀▀▄ ▄▀▀▄ █▄  █   █▀▀▄ █  █ █▀▀▀ █   ',
         '█ ▀ █ █  █ █  █ █ ▀▄█   █  █ █  █ █▀▀  █   ',
         '▀   ▀  ▀▀   ▀▀  ▀   ▀   ▀▀▀   ▀▀  ▀▀▀▀ ▀▀▀▀')
STARS = [(3,5), (8,7), (15,3), (14,6), (20,7), (25,4), (31,6), (38,7),
         (45,5), (51,7), (54,4), (65,5), (69,7), (74,5), (78,7), (70,3),
         (2,2), (59,7), (37,3)]
SUIT = ('..###...', '.##..#..', '.##..#..', '..###...',
        '#.##.###', '####....', '..#.#...', '.##.##..')
SLIDE = ('..####..', '###..###')
BACKSLIDE = ('##....##', '.######.')
DOTS = ((0,3), (1,4), (2,5), (6,7))


def sprite(suit, clock):
    """Pack an 8-dot-wide suit into four Braille cells, aligned to its hitbox."""
    pixels = SUIT
    if suit.slide:
        pixels = BACKSLIDE if suit.slide_dir < 0 else SLIDE
    if suit.jump:
        pixels = SUIT[:-2] + ('.##.##..', '.#...##.')
    elif suit.run and pixels is SUIT and int(clock*10) % 2:
        pixels = SUIT[:-2] + ('.##..#..', '##...##.')
    if suit.side < 0:
        pixels = tuple(row[::-1] for row in pixels)
    if suit.y % 2:
        pixels += ('........',)*2
    pixels = ('........',)*(-len(pixels) % 4) + pixels

    def cell(y, x):
        bits = sum(1 << bit for j, pair in enumerate(DOTS) for i, bit in enumerate(pair)
                   if pixels[y+j][x+i] == '#')
        return chr(0x2800 + bits) if bits else ' '

    return [''.join(cell(y,x) for x in range(0,8,2)) for y in range(0,len(pixels),4)]


def paint(cells):
    if "NO_COLOR" in os.environ:
        return "".join(ch for ch,_ in cells)
    line, current = [], None
    for char, shade in cells:
        if char != ' ' and shade != current:
            line.append(f'\033[38;5;{shade}m')
            current = shade
        line.append(char)
    if current is not None:
        line.append('\033[0m')
    return ''.join(line)


def render(game, size, mode, entry='', pilot='', audio=''):
    from ga1a_os.composer import colour
    width = min(101, size.columns-5)
    if size.columns < MIN_COLS or size.lines < MIN_ROWS:
        return [colour(f'  Enlarge to {MIN_COLS} × {MIN_ROWS}  ·  Esc quits'[:max(0,size.columns-1)], SKY)]
    depth = min(3, size.lines - MIN_ROWS + 1)
    grid = [[(' ', INK)]*width for _ in range(HEIGHT//2+depth)]

    def put(x, y, text, shade, solid=False):
        if -depth <= y < HEIGHT//2:
            for i,ch in enumerate(text, x):
                if 0 <= i < width and (solid or ch != ' '):
                    grid[y+depth][i] = ch, shade

    def col(x):
        return round((width-1)*x/WIDTH)

    def banner(y, text, shade):
        text = '  '+text+'  '
        put((width-len(text))//2, y, text, shade, True)

    clock = game.clock
    for i,(x,y) in enumerate(STARS):
        lit = (int(clock*2)+i*3) % 11 == 0
        put(col(x), y, '✦' if lit else '·', SKY if lit else 31)
    # The surface ends exactly under the outermost reachable sprite cell.
    # Draw two separate, tapered crusts. Leave the central lanes unobstructed.
    for suit in (game.blue, game.red):
        edge = col(suit.edge) + (1 if suit.side == 1 else -2)
        span = edge+1 if suit.side == 1 else width-edge
        for k in range(span):
            x = edge - suit.side*k
            # A bright rim over a darker, uneven underside.
            rim = '▀' if k in (0,span-1) else '█'
            put(x, -1, rim, 75 if k%8 < 2 else 33)
            if 1 < k < span-2:
                put(x, -2, '▀' if k in (2, span-3) else '█▓██▒██'[k%7], 25)
            if span//4 <= k < span - span//4:
                put(x, -3, '▀▓▀█▀▀▘'[k%7], 24)
    for x,y in ((22,-2),(32,0),(39,-3),(49,-1),(58,-2),(61,1)):
        put(col(x),y,'·',31)
    # A short meteor high above the playable lanes, dimmer than a pulse.
    phase = clock % 7
    if phase < .85 and mode == 'play':
        put(col(56-24*phase),8-int(3*phase),'✦⠊',31)
    # A two-colour flash splits into short trails behind the live shots.
    for x,y,_,_,life,hue in game.sparks:
        put(col(x),round(y)//2,'✦' if life > .23 else '·', GOLD if life > .28 else hue)
    age = RESPAWN - game.hold
    if age < .90:
        for origin, row, dx, vx, vy, glyph, shade in game.shards:
            y = row + round((vy*age - 19*age*age)/2)
            if y >= 0:
                put(col(origin+vx*age)+dx, y, glyph if age < .55 else '·', shade)
    for suit,base,light in ((game.blue,CYAN,159),(game.red,RED,PINK)):
        x = col(suit.x)
        if suit.hit:
            if age < .16:
                put(x-2, suit.y//2, '✦✹✦✧', GOLD if age < .08 else light)
            continue
        rows = sprite(suit, clock)
        if suit.slide:
            put(x-4 if suit.side*suit.slide_dir > 0 else x+2,0,'··',light)
        for i,row in enumerate(reversed(rows)):
            put(x-2, suit.y//2+i, row, base, True)
        if suit.flash:
            put(x+suit.side*2, suit.lane//2,'✦',GOLD)
    for bolt in game.bolts:
        x = col(bolt.x)
        dash = '▁' if bolt.y == LOW else '▔' if bolt.y == HIGH else '━'
        put(x-bolt.side, bolt.y//2, dash, 33 if bolt.side > 0 else 196)
        put(x, bolt.y//2, dash, 75 if bolt.side > 0 else RED)

    if mode == 'intro' or (mode == 'play' and not game.lives and not game.hold):
        for row, text in enumerate(TITLE):
            banner(8-row,text,(159,75,69)[row])
        if game.lives:
            banner(4, 'FIVE LIVES   ·   SPACE TO LAUNCH', CYAN)
            banner(2, 'Same height cancels  ·  Slide low, jump high', SKY)
        else:
            banner(4, f'GAME OVER   ·   SCORE {game.score}', RED)
            banner(2, 'Space  Play again     Esc  Chat', SKY)
    elif mode != 'play':
        banner(7, mode, GOLD)
    elif game.hold:
        banner(7,game.message, GOLD)
    elif game.level > 1 and game.ticks - (game.level-1)*LEVEL_TICKS < 60:
        banner(7, 'FASTER FIRE  ·  QUICKER SLIDES', GOLD)

    def frame(row):
        return '  '+colour('│',BLUE)+row+colour('│',BLUE)

    left = '  LIVES  ' + '◆'*game.lives + '◇'*(LIVES-game.lives)
    right = f'AUTO {game.level}/{len(FIRE_TICKS)}  '.rjust(len(left))
    middle = f'SCORE  {game.score:04d}'
    top = ' GA1A  ·  MOON DUEL '
    exit_hint = ' Exit  Esc · Q · /stop '
    lines = ['  '+colour('╭─', BLUE)+colour(top, SKY)+colour('─'*(width-len(top)-len(exit_hint)-2),BLUE)
             +colour(exit_hint,117)+colour('─╮',BLUE),
             frame(colour(left,CYAN)+colour(middle.center(width-len(left)-len(right)),GOLD)+colour(right,SKY))]
    lines += [frame(paint(row)) for row in reversed(grid)]
    controls = 'A D  move   W  jump   Space  slide'
    if width >= 70:
        controls = 'A D / ← →  move    W ↑  jump    Space  slide'
    if audio:
        if len(controls)+len(audio)+4 > width:
            controls = 'A D move   W jump   Space slide'
        controls += '    '+audio
    lines.append(frame(colour(controls.center(width), SKY)))
    tip = ' P  pause '
    if mode == 'play' and game.lives and not game.hold:
        if game.blue.at_limit == 1:
            tip = ' A + Space  ·  P pause '
        elif game.blue.at_limit == -1:
            tip = ' D + Space  ·  P pause '
        elif game.blue.slide_queued:
            tip = ' Slide queued · P pause '
        elif game.blue.slide and width >= 62:
            tip = ' Space again or W to jump · P pause '
        elif width >= 62:
            direction = '←' if game.blue.slide_dir < 0 else '→'
            tip = f' Space slides {direction}  ·  P pause '
    footer = ' '+(entry or pilot or 'Qwen4  ·  Jetson')[:min(24,width-len(tip)-4)]+' '
    lines.append('  '+colour('╰─', BLUE)+colour(footer, CYAN)
                 +colour('─'*(width-len(footer)-len(tip)-2), BLUE)+colour(tip, SKY)+colour('─╯',BLUE))
    return lines


@contextmanager
def pilot(local):
    # A dedicated, short-lived channel keeps game turns out of the chat protocol.
    script = pkgutil.get_data('ga1a_os', 'moon_pilot.py').decode()
    if local:
        args = [sys.executable, '-EsBu', '-c', script]
    else:
        remote = 'cd "$HOME/.local/share/ga1a-os/current" && exec python3 -EsBu -c ' + shlex.quote(script)
        args = ['/usr/bin/ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                '-o', 'ClearAllForwardings=yes', '-o', 'ConnectTimeout=5', 'jetson', remote]
    cwd = Path.home()/'.local/share/ga1a-os/current' if local else Path.home()
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, cwd=cwd, bufsize=0) as proc:
        try:
            yield proc
        finally:
            proc.stdin.close()
            try:
                proc.wait(.35)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(.5)
                except subprocess.TimeoutExpired:
                    proc.kill()


class PilotProblem(ConnectionError):
    """A fixed, player-facing status from the game's protocol."""


class IstaPilot:
    """One move at a time on the workstation's existing session."""
    def __init__(self, link):
        self.link = link
        self.pending = None

    def __enter__(self):
        self.worker = ThreadPoolExecutor(max_workers=1)
        return self

    def __exit__(self, *exc):
        # Drain the last move, including its done frame, before returning the
        # channel to chat. Propagate connection errors even on an early exit.
        self.worker.shutdown()
        if self.pending is not None:
            self.receive()

    def submit(self, state):
        if self.pending is not None:
            raise RuntimeError('Move already pending')
        self.pending = self.worker.submit(self.link.request, 'move', state)

    def receive(self):
        if not self.pending.done():
            return None
        future, self.pending = self.pending, None
        try:
            reply = future.result()
        except ValueError:
            return '!'  # The peer rejected this request and sent its done frame.
        except OSError as exc:
            raise ConnectionError('ISTA game link lost. Reopen ga1a.') from exc
        return reply if isinstance(reply, str) and len(reply) == 1 and reply in MOVES+'~-!' else '-'


class Arcade:
    def __init__(self, sound=None, *, link=None):
        self.sound = sound
        self.link = link
        self.model = 'ISTA' if link is not None else 'Qwen4'
        self.match = Match(sound=self.sound)
        self.intro = True
        self.paused = False
        self.entry = ''
        self.proc = None
        self.problem = ''
        self.reconnecting = False
        self.pilot = self.model+'  ·  Jetson'
        self.sent = None
        self.failures = 0
        self.next_call = 0
        self.delay = .60
        self.busy_checks = 0
        self.discard = False
        self.first = True
        self.active = time.monotonic()

    def key(self, key):
        self.active = time.monotonic()
        if key in ('\x03','\x04','\x1b','q','Q'):
            return False
        if self.entry:
            if key in ('\r','\n'):
                if self.entry == '/stop':
                    return False
                self.entry = ''
            elif key in ('\x7f','\b'):
                self.entry = self.entry[:-1]
            elif len(key) == 1 and '/stop'.startswith(self.entry + key.lower()):
                self.entry += key.lower()
            else:
                self.entry = ''
            return True
        if key == '/':
            self.entry = '/'
            return True
        if key.startswith('\x1b[200~'):
            return key[6:].strip().lower() != '/stop'
        if key.startswith(('\x1b[','\x1bO')):
            key = ARROWS.get(key[2:],'')
        key = key.lower()
        if key == 'm' and self.sound:
            self.sound.toggle()
            return True
        if self.problem:
            if key == 'r':
                self.problem = ''
                self.reconnecting = True
                self.next_call = 0
            return True
        if not self.match.lives:
            if key in (' ', 'r') and not self.match.hold:
                self.match = Match(sound=self.sound)
                self.first = True
                self.next_call = 0
                self.failures = 0
                self.busy_checks = 0
                self.discard = self.sent is not None
        elif self.intro:
            if key == ' ':
                self.intro = False
        elif key == 'p':
            self.paused = not self.paused
        elif key in ('a','d','w',' ') and not self.paused:
            self.match.action(key)
        return True

    def connected_frame(self, peers, local, now, small):
        # Never restart a service or take over a busy slot.
        if not self.problem:
            if self.proc is None and now < self.next_call:
                return 'RECONNECTING'
            try:
                if self.proc is None:
                    self.proc = peers.enter_context(IstaPilot(self.link) if self.link is not None else pilot(local))
                return self.update(self.proc, now, small)
            except OSError as exc:
                peers.close()
                self.proc = self.sent = None
                self.pilot = self.model+'  ·  Jetson'
                self.first = True
                self.discard = False
                self.failures = self.busy_checks = 0
                if isinstance(exc, PilotProblem):
                    self.problem = str(exc)
                elif self.link is not None:
                    # A lost or timed-out shared channel cannot be safely reused.
                    raise ConnectionError('ISTA game link lost. Reopen ga1a.') from exc
                elif not self.reconnecting:
                    self.reconnecting = True
                    self.next_call = now + .5
                    return 'RECONNECTING'
                else:
                    self.problem = 'MOVE TIMED OUT' if isinstance(exc, TimeoutError) else 'LINK LOST'
        return self.problem + '  ·  R retry  ·  Esc chat'

    def update(self, proc, now, small):
        game = self.match
        if not self.intro and game.lives and now-self.active >= 45:
            self.paused = True
        if self.paused or self.entry or small:
            return 'PAUSED   ·   P TO RESUME' if self.paused else 'PAUSED'
        reply = None
        if self.sent is not None:
            if self.link is not None:
                reply = proc.receive()
            elif select.select([proc.stdout],[],[],0)[0]:
                line = proc.stdout.readline(4)
                if not line:
                    raise ConnectionError
                reply = chr(line[0]) if len(line) == 2 and line.endswith(b'\n') else '!'
        if reply is not None:
            elapsed = now-self.sent
            self.sent = None
            if not self.discard and not game.hold and game.lives:
                if reply in MOVES:
                    if not self.first and .1 < elapsed < 1.2:
                        self.delay = .7*self.delay + .3*elapsed
                    game.combo(reply)
                    self.first = self.reconnecting = False
                    self.failures = 0
                    self.busy_checks = 0
                    self.next_call = now+.06
                    self.pilot = f'{self.model}  ·  {round(elapsed*1000)} ms'
                elif reply == '~':
                    # A slot check is cheap. Re-sample the live arena next time
                    # instead of queuing another generation against a busy slot.
                    self.busy_checks += 1
                    self.next_call = now+(.08 if self.busy_checks <= 4 else .35)
                else:
                    self.failures += 1
                    if self.failures >= 4:
                        raise PilotProblem('NO VALID MOVE' if reply == '-' else 'GATEWAY UNAVAILABLE')
                    self.next_call = now+.12
            self.discard = False
        if self.link is None and proc.poll() is not None:
            raise ConnectionError
        if self.busy_checks >= 15:
            raise PilotProblem(self.model.upper()+' BUSY')
        if self.sent is not None and now-self.sent > 8:
            raise TimeoutError
        if self.intro:
            return 'intro'
        if game.hold or not game.lives:
            self.busy_checks = 0
            self.failures = 0
            self.discard = self.sent is not None
            return 'play'
        if self.sent is None and now >= self.next_call:
            state = game.forecast(self.delay)
            if self.link is not None:
                proc.submit(state)
            else:
                proc.stdin.write(json.dumps(state).encode()+b'\n')
            self.sent = now
        if self.busy_checks >= 6 or (self.first and self.busy_checks):
            return self.model.upper()+' BUSY  ·  RETRYING'
        if self.reconnecting:
            return 'RECONNECTING'
        if self.failures >= 2 or (self.first and self.failures):
            return 'WAITING FOR '+self.model.upper()
        if self.sent is not None and now-self.sent > FLIGHT:
            return 'LINKING TO '+self.model.upper()
        return 'play'


def play(*, local=False, link=None):
    """Own the input area until exit. No alternate screen or scrollback flood."""
    if os.name != 'posix' or not sys.stdin.isatty() or os.environ.get('TERM','dumb') == 'dumb':
        print('  Moon Duel needs a Mac or Linux terminal.')
        return
    import termios
    import tty
    from ga1a_os import composer
    from ga1a_os.moon_audio import Sounds

    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    screen = composer.Screen()
    sound = Sounds(local)
    arcade = Arcade(sound, link=link)
    pending = []
    failed = False
    try:
        with ExitStack() as peers, sound:
            tty.setraw(fd, termios.TCSANOW)
            sys.stdout.write('\r\n'+composer.CSI+'?2004h')
            previous = time.monotonic()
            lag = 0
            while True:
                now = time.monotonic()
                size = os.get_terminal_size(fd)
                if not size.columns or not size.lines:
                    size = os.terminal_size((80, 24))
                small = size.columns < MIN_COLS or size.lines < MIN_ROWS
                mode = arcade.connected_frame(peers, local, now, small)
                if mode == 'play':
                    lag += min(.1, now-previous)
                    while lag >= STEP:
                        arcade.match.tick()
                        lag -= STEP
                previous = now
                audio = ('M  unmute' if sound.muted else 'M  mute') if sound.player else ''
                rows = render(arcade.match,size,mode,arcade.entry,arcade.pilot,audio)
                screen.draw((rows,len(rows)-1,0),size,cursor=False)
                if pending or select.select([fd],[],[],max(0,1/30-(time.monotonic()-now)))[0]:
                    if not arcade.key(composer.read_key(fd,pending)):
                        break
    except (EOFError, KeyboardInterrupt):
        pass
    except ConnectionError:
        raise
    except OSError:
        failed = True
    finally:
        try:
            screen.finish(None)
        finally:
            termios.tcsetattr(fd,termios.TCSANOW,saved)
    print(f'  Moon Duel   ·   Score {arcade.match.score}')
    if failed:
        print('  Moon Duel terminal error. Try /play in a fresh terminal.')
