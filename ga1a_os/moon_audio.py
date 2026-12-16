"""Short local arcade cues. Audio is optional and never travels to the model."""
import math
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import time
import wave


RATE = 22050
DURATIONS = {'blue': .073, 'red': .084, 'jump': .154, 'slide': .205, 'impact': .39}


def samples(cue):
    """Mono 16-bit PCM with short attacks and tapered tails."""
    count = round(RATE * DURATIONS[cue])
    rng = random.Random(17)
    data = bytearray()
    phase = rustle = 0
    for i in range(count):
        t = i / RATE
        u = i / (count-1)
        envelope = min(1, t/.004) * (1-u)**1.6
        if cue == 'slide':
            # Low-pass noise, gently brushed in. No sharp transient.
            rustle += .21 * (rng.uniform(-1,1) - rustle)
            sample = .046 * rustle * math.sin(math.pi*u)**1.5
        elif cue == 'impact':
            # A brief crack over a descending, filtered rumble.
            noise = rng.uniform(-1,1)
            rustle += (.23-.19*u) * (noise-rustle)
            phase += math.tau * (60 + 155*math.exp(-19*u)) / RATE
            sample = envelope * (.34*rustle + .14*math.sin(phase) + .16*noise*math.exp(-27*u))
        elif cue == 'jump':
            phase += math.tau * (390 + 540*u) / RATE
            sample = .105 * envelope * (math.sin(phase) + .13*math.sin(2*phase))
        else:
            phase += math.tau * (310 + 820*(1-u)**3) * (1 if cue == 'blue' else .71) / RATE
            sample = (.105 if cue == 'blue' else .078) * envelope * math.sin(phase)
        data.extend(struct.pack('<h', round(sample * 32767)))
    return bytes(data)


class Sounds:
    """Play private, precomputed clips without blocking the animation."""
    def __init__(self, local=False):
        self.player = None
        self.folder = None
        self.muted = False
        self.playing = []
        # A native session over SSH has no audio path back to the workstation.
        if local and 'SSH_CONNECTION' in os.environ:
            return
        paths = ('/usr/bin/afplay',) if sys.platform == 'darwin' else (
            '/usr/bin/pw-play', '/usr/bin/paplay', '/usr/bin/aplay')
        self.player = next((p for p in paths if os.access(p,os.X_OK)), None)

    def __enter__(self):
        if self.player:
            try:
                self.folder = tempfile.TemporaryDirectory(prefix='ga1a-duel-')
                for cue in DURATIONS:
                    with wave.open(self.path(cue), 'wb') as audio:
                        audio.setparams((1,2,RATE,0,'NONE','NONE'))
                        audio.writeframes(samples(cue))
            except (OSError, wave.Error):
                self.player = None
        return self

    def path(self, cue):
        return str(Path(self.folder.name) / (cue+'.wav'))

    def toggle(self):
        self.muted = not self.muted
        if self.muted:
            self.stop()

    def __call__(self, cue):
        if not cue or not self.player or self.muted or cue not in DURATIONS:
            return
        if cue == 'impact':
            self.stop()
        now = time.monotonic()
        running = []
        for proc, start in self.playing:
            code = proc.poll()
            if code is None:
                running.append((proc,start))
                if now-start > 2:
                    proc.kill()
                    self.player = None
            elif code:
                self.player = None
        self.playing = running
        if not self.player or len(running) >= 4:
            return
        try:
            proc = subprocess.Popen([self.player,self.path(cue)], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    cwd=self.folder.name)
            running.append((proc,now))
        except OSError:
            self.player = None

    def stop(self):
        for proc,_ in self.playing:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
        self.playing.clear()

    def __exit__(self, *exc):
        self.stop()
        if self.folder:
            self.folder.cleanup()
