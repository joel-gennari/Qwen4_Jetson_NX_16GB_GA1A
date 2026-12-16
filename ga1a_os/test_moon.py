"""Synthetic arena checks, without a running model or access to user files."""
import json
import os
import random
import struct
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from ga1a_os import moon, moon_audio, moon_pilot, terminal


def advance(game, frames):
    for _ in range(frames):
        game.tick()


class Arena(unittest.TestCase):
    def setUp(self):
        self.game = moon.Match(random.Random(42))
        self.game.lifts = []

    def test_fixed_flight_in_both_directions(self):
        g = self.game
        g.fire(g.blue)
        g.fire(g.red)
        advance(g,71)
        self.assertFalse(g.hold)
        advance(g,1)
        self.assertIn('LIFE LOST',g.message)
        self.assertEqual((g.score,g.lives),(1,4))

    def test_upgrades_change_count_only(self):
        for start,count in ((0,1),(10,2),(22,3)):
            g = moon.Match()
            g.clock = start
            g.lifts.clear()
            g.action(' ')
            g.action(' ')
            advance(g,20)
            self.assertEqual(len(g.bolts),count)
            advance(g,51)
            self.assertEqual((g.score,g.lives),(0,5))
            g.tick()
            self.assertEqual((g.score,g.lives),(1,5))
            advance(g,65)
            self.assertEqual((g.score,g.lives),(1,5))
            self.assertFalse(g.bolts)

    def test_block_and_prediction(self):
        g = self.game
        g.lifts = [moon.Lift(40,1,1,3)]
        g.action(' ')
        self.assertEqual(g.state()[1],-1)
        advance(g,38)
        self.assertTrue(g.sparks)
        self.assertFalse(g.bolts)
        advance(g,90)
        g.action(' ')
        self.assertEqual(g.state()[1],2)
        advance(g,72)
        self.assertEqual((g.score,g.lives),(1,5))

    def test_second_pulse_passes_through_shattered_line(self):
        for side in (1,-1):
            g = moon.Match(random.Random(7))
            g.clock = 10
            g.lifts = [moon.Lift(40, 1, 1, 3)]
            g.fire(g.blue if side == 1 else g.red)
            advance(g, 10)
            if side == 1:
                self.assertEqual(g.state()[1], 2)
            advance(g, 26)
            self.assertEqual(len(g.bolts),1)
            self.assertTrue(g.sparks)
            self.assertLess(g.lifts[0].y + g.lifts[0].height, 0)
            advance(g, 45)
            self.assertEqual((g.score,g.lives),(1,5) if side == 1 else (0,4))

    def test_dust_fades_and_barrier_returns(self):
        g = self.game
        g.lifts = [moon.Lift(35, 0, 1, 3)]
        g.action(' ')
        advance(g, 30)
        self.assertFalse(g.bolts)
        self.assertTrue(g.sparks)
        self.assertFalse(g.lifts[0].covers(0))
        advance(g, 61)
        self.assertFalse(g.sparks)
        advance(g, 75)
        self.assertTrue(g.lifts[0].covers(0))

    def test_crossing_order_and_independent_barriers(self):
        g = self.game
        g.lifts = [moon.Lift(x, 1, 1, 3) for x in (25,35)]
        g.bolts = [moon.Bolt(x,2,1) for x in (10,18,24)]
        self.assertEqual(g.interceptions(g.bolts), {1,2})
        advance(g, 30)
        self.assertEqual(len(g.bolts),1)
        self.assertAlmostEqual(g.bolts[0].x,10+30*moon.SPEED*moon.STEP)

    @unittest.skipUnless(os.name == 'posix','ANSI terminal')
    def test_clear_playfield_and_shot_colours(self):
        g = self.game
        g.lifts = [moon.Lift(37, 3, 1, 3), moon.Lift(46,-5,1,3)]
        g.fire(g.blue)
        g.fire(g.red)
        with patch.dict(os.environ):
            os.environ.pop('NO_COLOR', None)
            frame = ''.join(moon.render(g,os.terminal_size((100,24)),'play'))
            self.assertEqual(frame.count('┃'),1)
            self.assertEqual(frame.count('╹'),1)
            self.assertNotIn('▓',frame)
            self.assertIn('✦',frame)
            self.assertIn('\x1b[38;5;196m━',frame)
            self.assertIn('\x1b[38;5;33m━',frame)

    def test_prediction_includes_final_tick_and_does_not_change_play(self):
        g = self.game
        g.sound = Mock()
        g.action(' ')
        self.assertEqual(g.forecast(.6)[1],2)
        # Move the burst closer so both pulses arrive within 1.2 seconds.
        g.blue.advance = 10
        g.bolts[0].x += 10
        g.lifts = [moon.Lift(53,-1.1,2,3)]
        # Not yet above ground at chest height. The line rises into the shot.
        self.assertFalse(g.lifts[0].covers(2))
        g.queue.append((.15,g.blue))
        for _ in range(2):
            before = g.rng.getstate()
            self.assertEqual(g.forecast(.6)[1],2)
            self.assertEqual(before,g.rng.getstate())
        self.assertEqual(len(g.queue),1)
        self.assertEqual((g.score,g.lives),(0,5))
        self.assertEqual(g.clock,0)
        g.sound.assert_called_once_with('blue')
        g.queue.clear()
        self.assertEqual(g.forecast(.6)[1],-1)
        advance(g,72)
        self.assertEqual((g.score,g.lives),(0,5))

    def test_forecast_ignores_overhead_and_predicts_a_later_hit(self):
        g = self.game
        g.bolts = [moon.Bolt(30,6,1),moon.Bolt(10,1,1)]
        self.assertEqual(g.state()[1],6)
        self.assertEqual(g.forecast(.45)[1],1)
        advance(g,72)
        self.assertEqual((g.score,g.lives),(1,5))

    def test_evasion(self):
        for height,keys,point in [(2,'s',0),(2,'w',0),(1,'s',1),(1,'ds',0),(0,'ds',1)]:
            g = moon.Match()
            g.lifts.clear()
            g.bolts.append(moon.Bolt(71,height,-1))
            advance(g,50)
            for key in keys:
                g.action(key)
            advance(g,35)
            self.assertEqual(g.lives,5-point,(height,keys))

    def test_no_crossing_over(self):
        g = self.game
        for key,bound in [('d',10),('a',0)]:
            for _ in range(9):
                g.action(key)
                advance(g,20)
            self.assertEqual(g.blue.advance,bound)

    def test_jump_fires_at_takeoff_with_regular_burst_and_cooldown(self):
        g = self.game
        g.clock = 25
        g.combo('J')
        g.combo('J')
        self.assertEqual(len(g.bolts),1)
        self.assertEqual(len(g.queue),2)
        advance(g,20)
        self.assertEqual(len(g.bolts),3)
        self.assertEqual(g.bolts[0].y,2)
        self.assertGreater(g.bolts[-1].y,3)
        advance(g,52)
        self.assertEqual(g.lives,4)

    def test_endless_opponent_and_five_lives(self):
        a = moon.Arcade()
        a.intro = a.first = False
        g = a.match
        g.clock = 22
        for n in range(1,13):
            g.lifts.clear()
            g.fire(g.blue)
            advance(g,72)
            self.assertEqual((g.score,g.lives),(n,5))
            advance(g,65)
            self.assertFalse(g.hold)
            self.assertEqual(g.level,3)
        for remaining in reversed(range(5)):
            g.lifts.clear()
            g.fire(g.red)
            advance(g,72)
            self.assertEqual((g.score,g.lives),(12,remaining))
            advance(g,65)
            self.assertEqual(g.level,3)
        g.action(' ')
        before = g.clock
        advance(g,200)
        self.assertEqual(g.clock,before)
        self.assertEqual((g.score,g.lives),(12,0))
        a.key('R')
        self.assertEqual((a.match.score,a.match.lives,a.match.level),(0,5,1))
        self.assertTrue(a.first)

    def test_respawn_does_not_spend_upgrade_clock(self):
        g = self.game
        g.clock = 8.7
        g.fire(g.red)
        advance(g,72)
        self.assertEqual(g.lives,4)
        advance(g,64)
        self.assertEqual(g.level,1)
        advance(g,8)
        self.assertEqual(g.level,2)

    def test_micro_suits_match_collision_lanes(self):
        for side in (1,-1):
            for motion in ('','s','ds','w'):
                suit = moon.Suit(side)
                for key in motion:
                    suit.act(key)
                for i in range(60):
                    rows = moon.sprite(suit,i/60)
                    self.assertTrue(all(len(row)==4 for row in rows))
                    occupied = set()
                    for j,row in enumerate(reversed(rows)):
                        for ch in row.strip().replace(' ',''):
                            bits = ord(ch)-0x2800
                            self.assertIn(bits,range(1,256))
                            if bits & 0x1b:
                                occupied.add(suit.y//2*2+j*2+1)
                            if bits & 0xe4:
                                occupied.add(suit.y//2*2+j*2)
                    self.assertEqual(occupied,set(range(suit.y,suit.y+suit.height)))
                    suit.tick()

    def test_controls(self):
        for arrow,key in moon.ARROWS.items():
            a = moon.Arcade()
            b = moon.Arcade()
            for arc in (a,b):
                arc.key(' ')
                arc.first = False
            a.key('\x1b['+arrow)
            b.key(key)
            self.assertEqual(a.match.blue,b.match.blue)
        for sequence in ('q','\x1b','/stop\r','\x03'):
            arc = moon.Arcade()
            self.assertEqual([arc.key(key) for key in sequence],[True]*(len(sequence)-1)+[False])
        a.key('p')
        self.assertTrue(a.paused)
        a.key('p')
        self.assertFalse(a.paused)

    @unittest.skipUnless(os.name == 'posix','ANSI terminal')
    def test_layout_and_contrast(self):
        from ga1a_os import composer
        with patch.dict(os.environ,{'NO_COLOR':'1'}):
            for cols in (55,67,80,110,240):
                for mode in ('intro','play','PAUSED'):
                    rows = moon.render(self.game,os.terminal_size((cols,19)),mode)
                    self.assertEqual(len(rows),14)
                    self.assertIn('/stop',rows[0])
                    self.assertIn('LIVES  ◆◆◆◆◆',rows[1])
                    self.assertIn('SCORE  0000',rows[1])
                    self.assertEqual(rows[1].count('◆'),5)
                    self.assertNotIn('\x1b',''.join(rows))
                    self.assertEqual({composer.cells(r) for r in rows},{min(cols-1,105)})
            self.assertIn('Enlarge',moon.render(self.game,os.terminal_size((54,24)),'play')[0])


class Audio(unittest.TestCase):
    def test_slide_is_quiet_and_clips_fade(self):
        power = {}
        for cue,duration in moon_audio.DURATIONS.items():
            data = moon_audio.samples(cue)
            n = round(duration * moon_audio.RATE)
            values = struct.unpack(f'<{n}h',data)
            self.assertEqual((values[0],values[-1]),(0,0))
            power[cue] = sum(v*v for v in values)/n
            self.assertGreater(power[cue],0)
        for cue in ('blue','red','jump'):
            self.assertLess(power['slide'],power[cue]/16)

    def test_actions_and_mute(self):
        sound = Mock()
        a = moon.Arcade(sound)
        a.key(' ')
        a.first = False
        a.key(' ')
        a.key('d')
        a.key('s')
        a.key('s')
        a.key('w')
        advance(a.match,35)
        a.key('w')
        a.key('w')
        a.match.combo('D')
        self.assertEqual([c.args[0] for c in sound.call_args_list],['blue','slide','jump','red'])
        a.key('M')
        sound.toggle.assert_called_once_with()

    def test_private_clips_and_optional_playback(self):
        sound = moon_audio.Sounds()
        sound.player = '/dummy'
        with patch.object(moon_audio.subprocess,'Popen') as spawn, sound:
            directory = Path(sound.folder.name)
            self.assertTrue(Path(sound.path('jump')).is_file())
            spawn.return_value.poll.return_value = None
            sound('jump')
            sound.toggle()
            spawn.return_value.kill.assert_called_once()
            sound('blue')
            spawn.assert_called_once()
            sound.toggle()
            spawn.side_effect = OSError
            sound('red')
            self.assertIsNone(sound.player)
        self.assertFalse(directory.exists())


class Pilot(unittest.TestCase):
    def test_single_move_only(self):
        runtime = Mock()
        runtime.session.return_value = {'model_port':8094}
        runtime.get.return_value = [{'is_processing':False}]
        state = [3,2,0,1,0]

        def reply(text):
            yield b'data: {"choices":[{"delta":{"content":"**"}}]}'
            yield b'data: '+json.dumps({'choices':[{'delta':{'content':text}}]}).encode()

        for text,want in [(' D','D'),('A;','-'),('JUMP','-'),('\x1b[5m','-')]:
            with patch.object(terminal,'request',return_value=reply(text)) as call:
                self.assertEqual(moon_pilot.decide(runtime,terminal,state),want)
                body = call.call_args.args[-1]
                self.assertTrue(body['ga1a_direct'])
                self.assertEqual(body['messages'],[dict(role='user',content=moon_pilot.prompt(state))])
        runtime.get.return_value = [{'is_processing':True}]
        with patch.object(terminal,'request') as call:
            self.assertEqual(moon_pilot.decide(runtime,terminal,state),'~')
            call.assert_not_called()
        for bad in ('hello',[0]*4,[True]*5,[-8]*5):
            with self.assertRaises(ValueError):
                moon_pilot.prompt(bad)

    def test_single_flight_pause_and_stale_result(self):
        a = moon.Arcade()
        proc = Mock()
        proc.poll.return_value = None
        proc.stdout.readline.return_value = b'J\n'
        a.update(proc,0,False)
        proc.stdin.write.assert_not_called()
        a.key(' ')
        a.update(proc,1,False)
        with patch.object(moon.select,'select',return_value=([],[],[])):
            a.update(proc,2,False)
            proc.stdin.write.assert_called_once()
            self.assertEqual(len(json.loads(proc.stdin.write.call_args.args[0])),5)
            a.match.hold = 1
            a.update(proc,2.1,False)
        a.match.hold = 0
        a.key('p')
        with patch.object(moon.select,'select',return_value=([proc.stdout],[],[])):
            a.update(proc,2.2,False)
            proc.stdout.readline.assert_not_called()
            a.key('p')
            a.update(proc,2.3,False)
            self.assertEqual(a.match.red.jump,0)
            a.update(proc,3,False)
            self.assertEqual(a.match.red.jump,1)
            self.assertIn('PAUSED',a.update(proc,a.active+46,False))

    def test_short_busy_check_keeps_moving_and_refreshes_state(self):
        a = moon.Arcade()
        a.first = a.intro = False
        a.match.lifts = []
        proc = Mock()
        proc.poll.return_value = None
        proc.stdout.readline.side_effect = [b'~\n', b'D\n']
        with patch.object(moon.select,'select',return_value=([proc.stdout],[],[])):
            self.assertEqual(a.update(proc,0,False),'play')
            self.assertEqual(a.update(proc,.01,False),'play')
            self.assertEqual(a.update(proc,.05,False),'play')
            proc.stdin.write.assert_called_once()
            a.key(' ')
            self.assertEqual(a.update(proc,.10,False),'play')
            self.assertEqual(json.loads(proc.stdin.write.call_args.args[0])[1],2)
            with patch.object(moon.select,'select',return_value=([],[],[])):
                self.assertEqual(a.update(proc,.65,False),'play')
            self.assertEqual(a.update(proc,.7,False),'play')
            self.assertTrue(a.match.red.duck)
            self.assertEqual(a.busy_checks,0)

    def test_sustained_busy_slot_still_yields(self):
        a = moon.Arcade()
        a.first = a.intro = False
        proc = Mock()
        proc.poll.return_value = None
        proc.stdout.readline.return_value = b'~\n'
        with patch.object(moon.select,'select',return_value=([proc.stdout],[],[])):
            for i in range(6):
                a.update(proc,i,False)
                result = a.update(proc,i+.01,False)
            self.assertIn('WAITING',result)
            with self.assertRaises(ConnectionError):
                for i in range(6,16):
                    a.update(proc,i,False)
                    a.update(proc,i+.01,False)

    def test_pending_question_and_chat_preserved(self):
        from ga1a_os import desktop
        link = Mock(pending=True,live=True)
        session = desktop.Session(None,link,None,True)
        with patch.object(moon,'play') as play:
            with self.assertRaises(ValueError):
                session.turn('/play')
            play.assert_not_called()
            link.pending = False
            session.turn('/play')
            play.assert_called_once_with()
            link.request.assert_not_called()
            self.assertTrue(session.live)
