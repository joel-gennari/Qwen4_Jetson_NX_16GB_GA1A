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
STEP = 1 / 60
SPEED = 52.5  # 63 cells from muzzle to the far suit in 1.2 seconds.
CYAN, BLUE, SKY, INK, RED, PINK, GOLD = 87, 69, 117, 24, 203, 217, 221
ARROWS = {'A':'w', 'B':'s', 'C':'d', 'D':'a'}


@dataclass
class Suit:
    side: int
    advance: float = 0
    run: float = 0
    jump: float = 0
    duck: float = 0
    slide: float = 0
    reload: float = 0
    flash: float = 0

    @property
    def x(self):
        return 6 + self.advance if self.side == 1 else WIDTH - 6 - self.advance

    @property
    def y(self):
        return round(5 * 4 * self.jump * (1 - self.jump))

    @property
    def height(self):
        return 1 if self.slide else 2 if self.duck else 4

    def act(self, key):
        if key == 'w' and not (self.jump or self.slide):
            self.duck = 0
            self.jump = 1
            return 'jump'
        elif key in ('a','d') and not self.slide:
            self.run = .26 if key == 'd' else -.26
            if self.run > 0 and self.duck > .35:
                return self.act('s')
        elif key == 's' and not (self.jump or self.slide):
            if self.run > 0:
                self.slide, self.duck = .56, 0
                return 'slide'
            else:
                self.duck = .64

    def tick(self):
        velocity = 15 if self.slide else 9 if self.run > 0 else -9 if self.run < 0 else 0
        self.advance = max(0, min(10, self.advance + STEP * velocity))
        self.run = max(0, self.run - STEP) if self.run > 0 else min(0, self.run + STEP)
        for key in ('jump','duck','slide','reload','flash'):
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
        self.clock = self.hold = 0
        self.reset()

    def lift(self, lane, y=None):
        height = self.rng.choice((4, 5, 6))
        if y is None:
            y = -height - self.rng.uniform(1, 1.5)
        return Lift(25 + lane*10 + self.rng.randint(-2, 2), y,
                    self.rng.uniform(1.8, 2.3), height)

    def reset(self):
        self.last = -1
        self.blue, self.red = Suit(1), Suit(-1)
        self.bolts, self.sparks, self.queue = [], [], []
        self.lifts = [self.lift(i, y) for i, y in enumerate((8, 1, 12, -6))]
        self.message = ''

    @property
    def level(self):
        return 1 + (self.clock >= 10) + (self.clock >= 22)

    def fire(self, suit):
        if suit.reload:
            return
        suit.reload = .34 + .07 * (self.level-1)
        self.pulse(suit)
        for i in range(1, self.level):
            self.queue.append((self.clock + .135*i, suit))

    def pulse(self, suit):
        if self.sound:
            self.sound('blue' if suit.side == 1 else 'red')
        suit.flash = .09
        self.bolts.append(Bolt(suit.x + 3 * suit.side, suit.y + min(2, suit.height-1), suit.side))

    def action(self, key):
        if self.hold or not self.lives:
            return
        if key == ' ':
            self.fire(self.blue)
        else:
            self.move(self.blue, key)

    def move(self, suit, key):
        cue = suit.act(key)
        if cue and self.sound:
            self.sound(cue)

    def interceptions(self, bolts):
        # Predict crossings in tick order. A line can stop only one pulse, even
        # if shots approach from opposite sides or share a burst.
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
        # Copy the event queue and random state together so scheduled pulses
        # refer to the copied suits. Forecasts cannot play sounds or score.
        future = deepcopy(self, {id(self.sound): None})
        reply_tick = round(min(.9, delay) / STEP)
        state = future.state() if not reply_tick else None
        for tick in range(1, round(1.2 / STEP)+1):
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
                 for y in (1, 2)]
        return [self.blue.y+self.blue.height-1, incoming.y if incoming else -1, *lanes, self.last]

    def combo(self, move):
        # Each move is a short sequence of the same keys the human uses.
        self.last = MOVES.index(move)
        for key in {'S':'ds', 'J':'w', 'D':'s', 'R':'a', 'A':'d', 'B':''}[move]:
            self.move(self.red, key)
        # Fire at takeoff. Delaying a jump shot by 75 ms sends even the
        # first pulse over a standing suit and bypasses the burst cooldown.
        self.fire(self.red)
        if move == 'B' and self.level == 1:
            self.queue.append((self.clock+.32, self.red))

    def burst(self, x, y, shade):
        for _ in range(8):
            self.sparks.append((x, y, self.rng.uniform(-12,12), self.rng.uniform(-5,9), .32, shade))

    def tick(self):
        self.sparks = [(x+vx*STEP,y+vy*STEP,vx,vy-19*STEP,t-STEP,hue)
                       for x,y,vx,vy,t,hue in self.sparks if t > STEP]
        if self.hold:
            self.hold = max(0, self.hold - STEP)
            if not self.hold and self.lives:
                self.reset()
            return
        if not self.lives:
            return
        self.clock += STEP
        self.blue.tick()
        self.red.tick()
        self.queue.sort(key=lambda event: event[0])
        while self.queue and self.queue[0][0] <= self.clock:
            self.pulse(self.queue.pop(0)[1])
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
            elif abs(bolt.x-target.x) <= 2 and target.y <= bolt.y < target.y+target.height:
                if bolt.side == 1:
                    red_impact = bolt.y
                else:
                    blue_hit = True
                self.burst(bolt.x, bolt.y, RED if target is self.red else CYAN)
            elif 0 < bolt.x < WIDTH:
                continue
            self.bolts.remove(bolt)
        # One point or life per suit per tick, even if several pulses connect.
        if red_impact is not None or blue_hit:
            self.hold = 1.05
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
DUCK = ('..###...', '.##..#..', '#####.##', '.##.##..')
SLIDE = ('..####..', '###..###')
DOTS = ((0,3), (1,4), (2,5), (6,7))


def sprite(suit, clock):
    """Pack an 8-dot-wide suit into four Braille cells, aligned to its hitbox."""
    pixels = SLIDE if suit.slide else DUCK if suit.duck else SUIT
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
    grid = [[(' ', INK)]*width for _ in range(HEIGHT//2+1)]

    def put(x, y, text, shade, solid=False):
        if -1 <= y < HEIGHT//2:
            for i,ch in enumerate(text, x):
                if 0 <= i < width and (solid or ch != ' '):
                    grid[y+1][i] = ch, shade

    def col(x):
        return round((width-1)*x/WIDTH)

    def banner(y, text, shade):
        text = '  '+text+'  '
        put((width-len(text))//2, y, text, shade, True)

    clock = game.clock
    for i,(x,y) in enumerate(STARS):
        lit = (int(clock*2)+i*3) % 11 == 0
        put(col(x), y, '✦' if lit else '·', SKY if lit else 31)
    for x in range(width):
        wave = math.sin(.34*x)+math.sin(.124*x+1)+.32*math.sin(.67*x+1)
        ridge = (wave+2.3)*.36
        if ridge >= 1:
            put(x, 0, '█', 17)
        put(x, int(ridge), '▁▂▃▄▅▆▇█'[int(ridge%1*8)], 17)
        put(x, -1, '▀', 33)
    for block in game.lifts:
        if mode == 'intro' and block.y > 3:
            continue
        bottom = math.floor(block.y)
        top = bottom + block.height - 1
        for row in range(max(0,bottom//2), top//2+1):
            line = '╹' if row*2 < bottom else '╻' if row*2 == top else '┃'
            put(col(block.x), row, line, SKY if row == top//2 else BLUE)
    # Dust fades behind the players and shots and never obscures the floor.
    for x,y,_,_,life,hue in game.sparks:
        if round(y) >= 0:
            dust = hue == SKY
            star = life > (.65 if dust else .18)
            put(col(x),round(y)//2,'✦' if star else '·', 31 if dust and life < .38 else hue)
    for suit,base,light in ((game.blue,CYAN,159),(game.red,RED,PINK)):
        x = col(suit.x)
        rows = sprite(suit, clock)
        if suit.slide:
            put(x-4 if suit.side > 0 else x+2,0,'··',light)
        for i,row in enumerate(reversed(rows)):
            put(x-2, suit.y//2+i, row, base, True)
        if suit.flash:
            put(x+suit.side*2, (suit.y+min(2,suit.height-1))//2,'✦',GOLD)
    for bolt in game.bolts:
        x = col(bolt.x)
        dash = '▁' if bolt.y == 0 else '▔' if bolt.y % 2 else '━'
        put(x-bolt.side, bolt.y//2, dash, 33 if bolt.side > 0 else 196)
        put(x, bolt.y//2, dash, 75 if bolt.side > 0 else RED)

    if mode == 'intro' or not game.lives:
        for row, text in enumerate(TITLE):
            banner(8-row,text,(159,75,69)[row])
        if game.lives:
            banner(4, 'FIVE LIVES   ·   SPACE TO LAUNCH', CYAN)
            banner(2, 'One hit breaks a barrier. Fire again!', SKY)
        else:
            banner(4, f'GAME OVER   ·   SCORE {game.score}', RED)
            banner(2, 'R  Play again     Esc  Chat', SKY)
    elif mode != 'play':
        banner(7, mode, GOLD)
    elif game.hold:
        banner(7,game.message, GOLD)
    elif any(t <= clock < t+1.1 for t in (10,22)):
        banner(7, ('DOUBLE' if game.level == 2 else 'TRIPLE')+' BURST', GOLD)

    def frame(row):
        return '  '+colour('│',BLUE)+row+colour('│',BLUE)

    left = '  LIVES  ' + '◆'*game.lives + '◇'*(LIVES-game.lives)
    right = f'BURST × {game.level}  '.rjust(len(left))
    middle = f'SCORE  {game.score:04d}'
    top = ' GA1A  ·  MOON DUEL '
    exit_hint = ' Exit  Esc · Q · /stop '
    lines = ['  '+colour('╭─', BLUE)+colour(top, SKY)+colour('─'*(width-len(top)-len(exit_hint)-2),BLUE)
             +colour(exit_hint,117)+colour('─╮',BLUE),
             frame(colour(left,CYAN)+colour(middle.center(width-len(left)-len(right)),GOLD)+colour(right,SKY))]
    lines += [frame(paint(row)) for row in reversed(grid)]
    controls = 'A D  move   W  jump   S  duck   Space  fire'
    if width >= 70:
        controls = 'A D / ← →  move    W ↑  jump    S ↓  duck    Space  fire'
    if audio:
        if len(controls)+len(audio)+4 > width:
            controls = 'WASD / Arrows   Space fire'
        controls += '    '+audio
    lines.append(frame(colour(controls.center(width), SKY)))
    footer = ' '+(entry or pilot or 'Qwen4  ·  Jetson')[:24]+' '
    tip = ' D + S  slide  ·  P  pause ' if width >= 62 else ' D+S slide  P pause '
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
            if key == 'r':
                self.match = Match(sound=self.sound)
                self.first = True
                self.next_call = 0
                self.failures = 0
                self.busy_checks = 0
                self.discard = self.sent is not None
        elif self.intro:
            if key == ' ':
                self.intro = False
                self.match.fire(self.match.blue)
        elif key == 'p':
            self.paused = not self.paused
        elif key in ('a','d','s','w',' ') and not self.paused and not self.first:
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
            state = game.forecast(0 if self.first else self.delay)
            proc.stdin.write(json.dumps(state).encode()+b'\n')
            self.sent = now
        if self.failures >= 2 or self.busy_checks >= 6:
            return 'WAITING FOR QWEN4'
        if self.first or (self.sent is not None and now-self.sent > 1.5):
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
