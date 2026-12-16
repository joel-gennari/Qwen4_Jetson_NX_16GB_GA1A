"""Moon Duel. Fixed-step arcade physics in an inline terminal panel."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
import json
import math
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
FLIGHT = 2.5
FLIGHT_TICKS = round(FLIGHT / STEP)
SPEED = (WIDTH - 2*SPAWN - 3 - 2) / FLIGHT  # Muzzle to the edge of the opposite suit at spawn.
FIRE_TICKS = (78, 63, 51, 42, 36)
SLIDE_TICKS = (36, 34, 32, 30, 28)
SLIDE_DISTANCE = MAX_ADVANCE / 2
RECOVERY = 6  # Upright ticks between slides, even on key repeat.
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
    recovery: int = 0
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
    def at_limit(self):
        if self.advance >= MAX_ADVANCE - 1e-9:
            return 1
        if self.advance <= -MAX_RETREAT + 1e-9:
            return -1
        return 0

    def act(self, key, level=1):
        if key == 'w' and not (self.jump or self.slide):
            self.jump = 1
            return 'jump'
        elif key in ('a','d') and not self.slide:
            self.slide_dir = 1 if key == 'd' else -1
            self.run = .26
        elif key == ' ' and not (self.jump or self.slide or self.recovery):
            if self.at_limit == self.slide_dir:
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
            if not self.slide:
                self.recovery = RECOVERY
        elif self.recovery:
            self.recovery -= 1
        self.advance = max(-MAX_RETREAT, min(MAX_ADVANCE, self.advance + travel))
        for key in ('run','jump','flash'):
            setattr(self, key, max(0, getattr(self, key) - STEP))


@dataclass
class Bolt:
    x: float
    y: int
    side: int


@dataclass
class Lift:
    x: int
    y: float
    speed: float
    height: int

    def covers(self, y, after=0):
        return 0 <= y - math.floor(self.y + after * self.speed) < self.height


class Match:
    def __init__(self, rng=None, sound=None):
        self.sound = sound
        self.rng = rng or random.Random()
        self.score = 0
        self.lives = LIVES
        self.ticks = self.hold = 0
        self.reset()

    def lift(self, lane, y=None):
        height = self.rng.choice((4, 5, 6))
        if y is None:
            y = -height - self.rng.uniform(1, 1.5)
        return Lift(25 + lane*10 + self.rng.randint(-2, 2), y,
                    self.rng.uniform(1.8, 2.3), height)

    def reset(self, direction=1):
        self.last = -1
        self.blue, self.red = Suit(1, slide_dir=direction), Suit(-1)
        self.bolts, self.sparks, self.shards = [], [], []
        self.shot_at = None
        self.lifts = [self.lift(i, y) for i, y in enumerate((8, 1, 12, -6))]
        self.message = ''

    @property
    def clock(self):
        return self.ticks * STEP

    @property
    def level(self):
        return min(len(FIRE_TICKS), 1 + self.ticks // LEVEL_TICKS)

    def pulse(self, suit):
        if self.sound:
            self.sound('blue' if suit.side == 1 else 'red')
        suit.flash = .09
        self.bolts.append(Bolt(suit.x + 3 * suit.side, suit.y + min(2, suit.height-1), suit.side))

    def action(self, key):
        if self.hold or not self.lives:
            return
        self.move(self.blue, key)

    def move(self, suit, key):
        cue = suit.act(key, self.level)
        if cue and self.sound:
            self.sound(cue)

    def interceptions(self, bolts):
        # Predict crossings in tick order. A line can stop only one pulse, even
        # when shots approach from opposite sides.
        crossings = []
        for i, bolt in enumerate(bolts):
            for j, line in enumerate(self.lifts):
                distance = (line.x - bolt.x) * bolt.side
                if distance > 0:
                    ticks = math.ceil(distance / (STEP * SPEED))
                    if line.covers(bolt.y, ticks * STEP):
                        crossings.append((ticks, i, j))
        stopped, broken = set(), set()
        for _, i, j in sorted(crossings):
            if i not in stopped and j not in broken:
                stopped.add(i)
                broken.add(j)
        return stopped

    def forecast(self, delay):
        """Predict one full flight assuming neither player presses another key."""
        # Advance the automatic firing clock and lift RNG only on the copy.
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
                return state
            if tick == reply_tick:
                state = future.state()
        # Account for shots that miss a moving suit or shatter on a new lift.
        state[1] = -1
        return state

    def state(self):
        stopped = self.interceptions(self.bolts)
        incoming = max((b for i, b in enumerate(self.bolts)
                        if b.side == 1 and b.x < self.red.x and i not in stopped),
                       key=lambda b: b.x, default=None)
        lanes = [int(len(self.bolts) in self.interceptions(self.bolts + [Bolt(self.red.x-3, y, -1)]))
                 for y in (0, 2)]
        return [self.blue.y+self.blue.height-1, incoming.y if incoming else -1, *lanes, self.last]

    def combo(self, move):
        # Each move is a short sequence of the same keys the human uses.
        self.last = MOVES.index(move)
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
        if self.shot_at is None or self.ticks - self.shot_at >= FIRE_TICKS[self.level-1]:
            self.shot_at = self.ticks
            self.pulse(self.blue)
            self.pulse(self.red)
        self.ticks += 1
        self.blue.tick()
        self.red.tick()
        for i, block in enumerate(self.lifts):
            block.y += block.speed * STEP
            if block.y >= HEIGHT:
                self.lifts[i] = self.lift(i)
        blue_hit = False
        red_impact = None
        for bolt in self.bolts[:]:
            before = bolt.x
            bolt.x += bolt.side * STEP * SPEED
            target = self.red if bolt.side == 1 else self.blue
            line = next((i for i, bar in enumerate(self.lifts)
                         if 0 < (bar.x-before)*bolt.side <= STEP*SPEED and bar.covers(bolt.y)), None)
            if line is not None:
                bar = self.lifts[line]
                for row in range(math.floor(bar.y), math.floor(bar.y) + bar.height):
                    if 0 <= row < HEIGHT:
                        for _ in range(3):
                            self.sparks.append((bar.x, row + self.rng.uniform(-.4, .4), self.rng.uniform(-8, 8),
                                                self.rng.uniform(2, 9), self.rng.uniform(.7, 1), SKY))
                self.lifts[line] = self.lift(line)
            elif abs(bolt.x-target.x) <= 2 + 1e-9 and target.y <= bolt.y < target.y+target.height:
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
    for block in game.lifts:
        if mode == 'intro' and block.y > 3:
            continue
        bottom = math.floor(block.y)
        top = bottom + block.height - 1
        for row in range(max(-depth,bottom//2), top//2+1):
            line = '╹' if row*2 < bottom else '╻' if row*2 == top else '┃'
            put(col(block.x), row, line, SKY if row == top//2 else BLUE)
    # Dust fades behind the players and shots and never obscures the floor.
    for x,y,_,_,life,hue in game.sparks:
        if round(y) >= 0:
            dust = hue == SKY
            star = life > (.65 if dust else .18)
            put(col(x),round(y)//2,'✦' if star else '·', 31 if dust and life < .38 else hue)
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
            put(x+suit.side*2, (suit.y+min(2,suit.height-1))//2,'✦',GOLD)
    for bolt in game.bolts:
        x = col(bolt.x)
        dash = '▁' if bolt.y == 0 else '▔' if bolt.y % 2 else '━'
        put(x-bolt.side, bolt.y//2, dash, 33 if bolt.side > 0 else 196)
        put(x, bolt.y//2, dash, 75 if bolt.side > 0 else RED)

    if mode == 'intro' or (not game.lives and not game.hold):
        for row, text in enumerate(TITLE):
            banner(8-row,text,(159,75,69)[row])
        if game.lives:
            banner(4, 'FIVE LIVES   ·   SPACE TO LAUNCH', CYAN)
            banner(2, 'Auto fire  ·  Space slides the way you moved', SKY)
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
    if mode == 'play' and game.lives and not game.hold and not game.blue.slide:
        if game.blue.at_limit == 1:
            tip = ' A + Space  ·  P pause '
        elif game.blue.at_limit == -1:
            tip = ' D + Space  ·  P pause '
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


class Arcade:
    def __init__(self, sound=None):
        self.sound = sound
        self.match = Match(sound=self.sound)
        self.intro = True
        self.paused = False
        self.entry = ''
        self.pilot = ''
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

    def update(self, proc, now, small):
        game = self.match
        if not self.intro and game.lives and now-self.active >= 45:
            self.paused = True
        if self.paused or self.entry or small:
            return 'PAUSED   ·   P TO RESUME' if self.paused else 'PAUSED'
        if self.sent is not None and select.select([proc.stdout],[],[],0)[0]:
            reply = proc.stdout.readline(4)
            if not reply:
                raise ConnectionError
            elapsed = now-self.sent
            self.sent = None
            if not self.discard and not game.hold and game.lives:
                if len(reply) == 2 and chr(reply[0]) in MOVES:
                    if not self.first and .1 < elapsed < 1.2:
                        self.delay = .7*self.delay + .3*elapsed
                    game.combo(chr(reply[0]))
                    self.first = False
                    self.failures = 0
                    self.busy_checks = 0
                    self.next_call = now+.06
                    self.pilot = f'Qwen4  ·  {round(elapsed*1000)} ms'
                elif reply == b'~\n':
                    # A slot check is cheap. Re-sample the live arena next time
                    # instead of queuing another generation against a busy slot.
                    self.busy_checks += 1
                    self.next_call = now+(.08 if self.busy_checks <= 4 else .35)
                else:
                    self.failures += 1
                    self.next_call = now+.12
            self.discard = False
        if (proc.poll() is not None or self.failures >= 4 or self.busy_checks >= 15
                or (self.sent is not None and now-self.sent > 8)):
            raise ConnectionError
        if self.intro:
            return 'intro'
        if game.hold or not game.lives:
            self.busy_checks = 0
            self.failures = 0
            self.discard = self.sent is not None
            return 'play'
        if self.sent is None and now >= self.next_call:
            state = game.forecast(self.delay)
            proc.stdin.write(json.dumps(state).encode()+b'\n')
            self.sent = now
        if self.failures >= 2 or self.busy_checks >= 6:
            return 'WAITING FOR QWEN4'
        if self.sent is not None and now-self.sent > FLIGHT:
            return 'LINKING TO QWEN4'
        return 'play'


def play(*, local=False):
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
    arcade = Arcade(sound)
    pending = []
    failed = False
    try:
        with pilot(local) as proc, sound:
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
                mode = arcade.update(proc, now, small)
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
    except OSError:
        failed = True
    finally:
        try:
            screen.finish(None)
        finally:
            termios.tcsetattr(fd,termios.TCSANOW,saved)
    print(f'  Moon Duel   ·   Score {arcade.match.score}')
    if failed:
        print('  Qwen4 unavailable or busy. Try /doctor, then /play.')
