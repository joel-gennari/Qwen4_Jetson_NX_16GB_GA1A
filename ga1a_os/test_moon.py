"""Synthetic arena checks, without a running model or access to user files."""
from contextlib import ExitStack, nullcontext
from io import BytesIO
import json
import os
import random
import re
import struct
from pathlib import Path
from threading import Event
import unittest
from unittest.mock import Mock, patch

from ga1a_os import moon, moon_audio, moon_pilot, terminal


def advance(game, frames):
    for _ in range(frames):
        game.tick()


class Arena(unittest.TestCase):
    def setUp(self):
        self.game = moon.Match(random.Random(42))

    def test_fixed_flight_in_both_directions(self):
        g = self.game
        self.assertAlmostEqual(moon.FLIGHT_TICKS * moon.STEP, 2.5)
        for side in (1,-1):
            g = moon.Match()
            g.bolts = [moon.Bolt(9 if side==1 else 71,moon.LOW,side)]
            advance(g,149)
            self.assertFalse(g.hold)
            g.tick()
            self.assertTrue(g.hold)
            self.assertEqual((g.score,g.lives),(1,5) if side==1 else (0,4))

    def test_equal_automatic_cadence_with_no_trigger_or_model_bonus(self):
        for level,period in enumerate((78,63,51,42,36)):
            g = moon.Match()
            g.ticks = level*moon.LEVEL_TICKS
            g.action(' ')
            self.assertFalse(g.bolts)
            advance(g,period)
            self.assertEqual([b.side for b in g.bolts],[1,-1])
            g.tick()
            self.assertEqual([b.side for b in g.bolts],[1,-1,1,-1])
            self.assertEqual([b.y for b in g.bolts[:2]],[0,2])
            self.assertAlmostEqual(g.bolts[0].x,9+(period+1)*63/150)

    def test_slides_lower_shots_without_delaying_auto_fire(self):
        for level,period in enumerate(moon.FIRE_TICKS):
            g = moon.Match()
            g.ticks = level * moon.LEVEL_TICKS
            advance(g,period-10)
            g.action(' ')
            g.combo('S')
            advance(g,10)
            self.assertEqual(g.shot_at,level * moon.LEVEL_TICKS)
            g.tick()
            self.assertEqual([bolt.y for bolt in g.bolts[-2:]],[0,0])
            g.bolts.clear()
            advance(g,period-1)
            self.assertFalse(g.bolts)
            g.tick()
            self.assertEqual([bolt.y for bolt in g.bolts],[2,2])

    def test_all_three_lanes_cancel_only_matching_shots(self):
        for blue in (moon.LOW,moon.MIDDLE,moon.HIGH):
            for red in (moon.LOW,moon.MIDDLE,moon.HIGH):
                g = moon.Match()
                g.shot_at = 0
                g.bolts = [moon.Bolt(39.7,blue,1),moon.Bolt(40.3,red,-1)]
                g.tick()
                self.assertEqual(len(g.bolts),0 if blue==red else 2)
                self.assertEqual(bool(g.sparks),blue==red)
                self.assertEqual((g.score,g.lives,g.hold),(0,5,0))
                advance(g,21)
                self.assertFalse(g.sparks)

    def test_airborne_shots_meet_even_at_different_jump_phases(self):
        g = self.game
        g.blue.jump,g.red.jump = .9,.35
        g.tick()
        self.assertEqual([bolt.y for bolt in g.bolts],[6,6])
        advance(g,72)
        self.assertFalse(g.sparks)
        g.tick()
        self.assertTrue(g.sparks)
        self.assertFalse(g.bolts)

    def test_pose_explodes_once_and_resets(self):
        g = self.game
        g.sound = Mock()
        g.blue.jump = .5
        g.bolts = [moon.Bolt(8.2,6,-1) for _ in range(2)]
        g.tick()
        self.assertEqual(g.lives,4)
        self.assertTrue(g.blue.hit)
        self.assertFalse(g.red.hit)
        self.assertTrue(g.shards)
        self.assertTrue(all(part[1] >= 2 for part in g.shards))
        advance(g,65)
        self.assertFalse(g.blue.hit)
        self.assertFalse(g.shards)
        self.assertEqual([c.args[0] for c in g.sound.call_args_list].count('impact'),1)

    def test_one_shot_cancels_only_nearest_approaching_opponent(self):
        g = self.game
        far,near,passed = [moon.Bolt(x,2,1) for x in (39.2,39.8,40.1)]
        g.bolts = [far,moon.Bolt(40,2,-1),near,passed]
        g.clashes()
        self.assertEqual(g.bolts,[far,passed])
        self.assertAlmostEqual(g.sparks[0][0],39.9)

    @unittest.skipUnless(os.name == 'posix','ANSI terminal')
    def test_clear_playfield_and_shot_colours(self):
        g = self.game
        g.tick()
        with patch.dict(os.environ):
            os.environ.pop('NO_COLOR', None)
            rows = moon.render(g,os.terminal_size((100,24)),'play')
            frame = ''.join(rows[:2+moon.HEIGHT//2])
            self.assertEqual(frame.count('┃'),0)
            self.assertEqual(frame.count('╹'),0)
            self.assertNotIn('▓',frame)
            self.assertIn('✦',frame)
            self.assertIn('\x1b[38;5;196m━',frame)
            self.assertIn('\x1b[38;5;33m━',frame)

    def test_prediction_includes_final_tick_and_does_not_change_play(self):
        g = self.game
        g.sound = Mock()
        for _ in range(2):
            before = g.rng.getstate()
            self.assertEqual(g.forecast(.6)[1],-1)
            self.assertEqual(before,g.rng.getstate())
        self.assertEqual(g.bolts,[])
        self.assertEqual((g.score,g.lives),(0,5))
        self.assertEqual(g.clock,0)
        g.sound.assert_not_called()
        g.bolts = [moon.Bolt(9,0,1)]
        self.assertEqual(g.forecast(.6)[1],0)
        advance(g,150)
        self.assertEqual((g.score,g.lives),(1,5))

    def test_forecast_ignores_overhead_and_predicts_a_later_hit(self):
        g = self.game
        g.bolts = [moon.Bolt(30,6,1),moon.Bolt(10,0,1)]
        self.assertEqual(g.forecast(.45)[1],0)
        advance(g,149)
        self.assertEqual((g.score,g.lives),(1,5))

    def test_forecast_sees_deadlock_and_low_shot_breaking_through(self):
        g = self.game
        self.assertEqual(g.forecast(.6),[2,-1,0,42,-1])
        g.action(' ')
        self.assertEqual(g.forecast(.6),[2,0,0,42,114])
        self.assertEqual(g.forecast(0),[0,0,0,0,150])
        advance(g,150)
        self.assertTrue(g.red.hit)
        self.assertFalse(g.blue.hit)

    def test_shot_countdown_matches_level_boundaries(self):
        g = self.game
        for tick in range(5 * moon.LEVEL_TICKS):
            expected = 0
            if g.shot_at is not None:
                while tick+expected-g.shot_at < moon.FIRE_TICKS[min(4,(tick+expected)//720)]:
                    expected += 1
            self.assertEqual(g.shot_due,expected)
            g.tick()
            self.assertFalse(g.hold)
            self.assertLessEqual(len(g.bolts),6)
        self.assertEqual((g.score,g.lives),(0,5))

    def test_evasion(self):
        for height,keys,point in [(2,'s',1),(2,'w',0),(2,'d ',0),(2,'a ',0),(0,'w',0),(0,'d ',1)]:
            g = moon.Match()
            g.shot_at = 0
            g.bolts.append(moon.Bolt(8+21*moon.STEP*moon.SPEED,height,-1))
            for key in keys:
                g.action(key)
            advance(g,35)
            self.assertEqual(g.lives,5-point,(height,keys))

    def test_no_crossing_over(self):
        g = self.game
        for key,bound in [('d',10),('a',-2)]:
            for _ in range(9):
                g.action(key)
                for _ in range(20):
                    g.blue.tick()
            self.assertEqual(g.blue.advance,bound)

    def test_space_launches_then_slides_forward(self):
        a = moon.Arcade()
        a.key('\r')
        self.assertTrue(a.intro)
        a.key(' ')
        self.assertFalse(a.intro)
        for key in ('s','S','\x1b[B','\x1bOB'):
            a.key(key)
            self.assertEqual(a.match.blue,moon.Suit(1))
        a.key(' ')
        a.match.tick()
        self.assertGreater(a.match.blue.advance,0)
        self.assertEqual(a.match.blue.height,1)

    def test_direction_survives_wait_jump_and_respawn(self):
        for key,sign in [('d',1),('a',-1),('\x1b[C',1),('\x1b[D',-1)]:
            a = moon.Arcade()
            a.key(' ')
            blue = a.match.blue
            blue.advance = 4
            a.key(key)
            a.key('w')
            advance(a.match,100)
            x = blue.x
            a.key(' ')
            self.assertEqual(blue.slide_dir,sign)
            self.assertEqual(blue.height,1)
            advance(a.match,8)
            self.assertGreater((blue.x-x)*sign,0)
            a.match.hold = moon.RESPAWN
            advance(a.match,65)
            self.assertEqual(a.match.blue.slide_dir,sign)
            self.assertEqual(a.match.blue.height,4)

    def test_sliding_into_either_edge_is_blocked_for_both_players(self):
        g = self.game
        g.sound = Mock()
        for suit in (g.blue,g.red):
            for bound,into,away in [(10,'d','a'),(-2,'a','d')]:
                suit.advance = bound
                g.move(suit,into)
                g.sound.reset_mock()
                for _ in range(50):
                    g.move(suit,' ')
                    suit.tick()
                self.assertEqual((suit.height,suit.advance),(4,bound))
                g.sound.assert_not_called()
                g.move(suit,away)
                g.move(suit,' ')
                suit.tick()
                self.assertEqual(suit.height,1)
                self.assertNotEqual(suit.advance,bound)
                g.sound.assert_called_once_with('slide')
                for _ in range(42):
                    suit.tick()

    def test_no_stationary_dodge_at_an_edge(self):
        g = self.game
        g.blue.advance = moon.MAX_ADVANCE
        g.bolts = [moon.Bolt(g.blue.x+2.1,3,-1)]
        g.action(' ')
        g.tick()
        self.assertEqual(g.lives,4)

    def test_faster_slides_cover_same_ground_and_allow_instant_reversal(self):
        for level,ticks in enumerate((36,34,32,30,28)):
            g = moon.Match()
            g.ticks = (level+1)*moon.LEVEL_TICKS-1
            g.action(' ')
            self.assertEqual(g.blue.slide,ticks)
            advance(g,ticks)
            self.assertAlmostEqual(g.blue.advance,5)
            g.action('a')
            g.action(' ')
            self.assertEqual(g.blue.height,1)
            self.assertEqual(g.blue.slide_dir,-1)

    def test_run_and_double_tap_space_to_wall_at_every_level(self):
        for level,ticks in enumerate(moon.SLIDE_TICKS):
            sound = Mock()
            a = moon.Arcade(sound)
            a.key(' ')
            g = a.match
            g.ticks = level * moon.LEVEL_TICKS
            a.key('d')
            advance(g,4)
            a.key(' ')
            advance(g,3)
            a.key('d')
            a.key(' ')
            self.assertTrue(g.blue.slide_queued)
            for _ in range(ticks-3):
                g.tick()
                self.assertEqual(g.blue.height,1)
            self.assertAlmostEqual(g.blue.advance,5.6)
            self.assertFalse(g.blue.slide_queued)
            self.assertEqual(g.blue.slide,ticks)
            for _ in range(ticks+8):
                a.key(' ')
                g.tick()
            self.assertEqual((g.blue.at_limit,g.blue.height,g.blue.slide_queued),(1,4,False))
            self.assertEqual([c.args[0] for c in sound.call_args_list].count('slide'),2)
            a.key('a')
            a.key(' ')
            g.tick()
            self.assertLess(g.blue.advance,10)
            self.assertEqual(g.blue.height,1)

    def test_buffer_coalesces_repeats_and_has_no_collision_gap(self):
        g = self.game
        g.blue.advance = -2
        g.action(' ')
        for _ in range(12):
            g.action(' ')
        advance(g,35)
        g.bolts.append(moon.Bolt(g.blue.x+1,2,-1))
        g.tick()
        self.assertFalse(g.blue.hit)
        self.assertTrue(g.blue.slide)
        advance(g,37)
        self.assertAlmostEqual(g.blue.advance,8)
        self.assertFalse(g.blue.slide)

    def test_reverse_or_jump_interrupts_a_queued_slide(self):
        for key in ('w',' '):
            g = moon.Match()
            g.action(' ')
            advance(g,12)
            g.action(' ')
            x = g.blue.x
            g.action('a')
            g.action(key)
            g.tick()
            self.assertLess(g.blue.x,x)
            self.assertFalse(g.blue.slide_queued)
            self.assertEqual(g.blue.lane,moon.HIGH if key=='w' else moon.LOW)
            advance(g,60)
            self.assertFalse(g.blue.slide)

    def test_jump_back_from_front_edge_with_arrows(self):
        a = moon.Arcade()
        a.key(' ')
        a.key(' ')
        a.key(' ')
        advance(a.match,72)
        self.assertEqual(a.match.blue.at_limit,1)
        a.key('\x1b[D')
        a.key('\x1b[A')
        advance(a.match,10)
        self.assertGreater(a.match.blue.y,0)
        self.assertLess(a.match.blue.advance,moon.MAX_ADVANCE)

    def test_jump_out_of_slide_then_buffer_landing(self):
        g = self.game
        g.action(' ')
        advance(g,8)
        g.action(' ')
        g.action('w')
        self.assertEqual(g.blue.lane,moon.HIGH)
        self.assertFalse(g.blue.slide_queued)
        g.action(' ')
        self.assertFalse(g.blue.slide_queued)
        advance(g,54)
        g.action('a')
        g.action(' ')
        self.assertTrue(g.blue.slide_queued)
        x = g.blue.x
        advance(g,8)
        self.assertEqual(g.blue.lane,moon.LOW)
        self.assertLess(g.blue.x,x)

    def test_two_late_shots_can_be_dodged_with_opposite_slides(self):
        g = self.game
        g.ticks = 4 * moon.LEVEL_TICKS
        # Clear lane, two incoming shots exactly one top-level interval apart.
        g.bolts = [moon.Bolt(g.blue.x+2 + ticks*moon.STEP*moon.SPEED,2,-1)
                   for ticks in (14,50)]
        g.action(' ')
        advance(g,34)
        self.assertEqual(g.blue.height,4)
        self.assertAlmostEqual(g.blue.advance,5)
        g.action('a')
        g.action(' ')
        advance(g,32)
        self.assertAlmostEqual(g.blue.advance,0)
        self.assertEqual((g.lives,g.hold),(5,0))
        self.assertFalse(any(b.side < 0 and abs(b.x-g.blue.x) <= 2 for b in g.bolts))

    def test_endless_opponent_and_five_lives(self):
        a = moon.Arcade()
        a.intro = a.first = False
        g = a.match
        g.ticks = 25*60
        for n in range(1,13):
            g.bolts.append(moon.Bolt(71.9,2,1))
            g.tick()
            self.assertEqual((g.score,g.lives),(n,5))
            advance(g,65)
            self.assertFalse(g.hold)
            self.assertEqual(g.level,3)
        for remaining in reversed(range(5)):
            g.bolts.append(moon.Bolt(8.1,2,-1))
            g.tick()
            self.assertEqual((g.score,g.lives),(12,remaining))
            advance(g,65)
            self.assertEqual(g.level,3)
        g.action(' ')
        before = g.clock
        advance(g,200)
        self.assertEqual(g.clock,before)
        self.assertEqual((g.score,g.lives),(12,0))
        a.key(' ')
        self.assertEqual((a.match.score,a.match.lives,a.match.level),(0,5,1))
        self.assertTrue(a.first)

    def test_respawn_does_not_spend_upgrade_clock(self):
        g = self.game
        g.bolts = [moon.Bolt(71,0,-1)]
        g.ticks = 564
        advance(g,150)
        self.assertEqual(g.lives,4)
        advance(g,64)
        self.assertEqual(g.level,1)
        advance(g,8)
        self.assertEqual(g.level,2)

    @unittest.skipUnless(os.name == 'posix','ANSI terminal')
    def test_visible_ledges_match_both_forward_limits(self):
        g = self.game
        for suit in (g.blue,g.red):
            for _ in range(4):
                suit.act('d')
                suit.act(' ')
                for _ in range(40):
                    suit.tick()
            self.assertEqual(suit.x,suit.edge)
        with patch.dict(os.environ,{'NO_COLOR':'1'}):
            for columns in (55,80,150):
                for height in (15,16,24):
                    rows = moon.render(g,os.terminal_size((columns,height)),'play')
                    self.assertLess(len(rows),height)
                    floor = rows[2+moon.HEIGHT//2][3:-1]
                    left = round((len(floor)-1)*g.blue.x/moon.WIDTH)+1
                    right = round((len(floor)-1)*g.red.x/moon.WIDTH)-2
                    self.assertEqual((floor[left],floor[right]),('▀','▀'))
                    self.assertFalse(set(floor[left+1:right]) & set('▀█'))
                    self.assertIn('Space  slide',rows[-2])
        for suit in (g.blue,g.red):
            suit.act('a')
            suit.act(' ')
            suit.tick()
            self.assertLess(suit.advance,moon.MAX_ADVANCE)

    def test_micro_suits_match_collision_lanes(self):
        for side in (1,-1):
            for motion in ('','d ','a ','w'):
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
    def test_edge_hints_fit_small_terminals(self):
        from ga1a_os import composer
        for position,hint in ((10,'A + Space'),(-2,'D + Space')):
            self.game.blue.advance = position
            rows = moon.render(self.game,os.terminal_size((55,15)),'play',
                               pilot='x'*24,audio='M  unmute')
            self.assertIn(hint,rows[-1])
            visible = [re.sub(r'\x1b\[[0-9;]*m','',row) for row in rows]
            self.assertEqual({composer.cells(row) for row in visible},{54})

    @unittest.skipUnless(os.name == 'posix','ANSI terminal')
    def test_layout_and_contrast(self):
        from ga1a_os import composer
        with patch.dict(os.environ,{'NO_COLOR':'1'}):
            for cols in (55,67,80,110,240):
                for mode in ('intro','play','PAUSED'):
                    rows = moon.render(self.game,os.terminal_size((cols,19)),mode)
                    self.assertEqual(len(rows),16)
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
        a.key('d')
        a.key(' ')
        a.key(' ')
        a.key('w')
        advance(a.match,37)
        a.key('w')
        a.key('w')
        a.match.combo('R')
        self.assertEqual([c.args[0] for c in sound.call_args_list],['slide','jump','blue','red'])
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
    def test_ista_direct_move_uses_strict_prompt_from_start(self):
        model = Mock(terminal=terminal)
        state = [2, 0, 0, 10, 9]
        for text, expected in [(' J', 'J'), ('JUMP', '-'), ('#', '-'), ('\x1b', '-')]:
            stream = BytesIO(b'data: '+json.dumps({'choices':[{'delta':{'content':text}}]}).encode()+b'\n')
            model.http.return_value = BytesIO(b'[{"is_processing":false}]')
            model.transport.return_value = stream
            self.assertEqual(moon_pilot.ista_decide(model, state), expected)
            self.assertTrue(stream.closed)
            model.http.assert_called_with('/slots')
            question = moon_pilot.prompt(state)+' Return only the capital letter of one available move.'
            model.transport.assert_called_with(None, '/chat/completions',
                                               terminal.request_body([], question, True, 'off'), scope=None)
        model.transport.reset_mock()
        model.http.return_value = BytesIO(b'[{"is_processing":true}]')
        self.assertEqual(moon_pilot.ista_decide(model, state), '~')
        model.transport.assert_not_called()
        model.http.reset_mock()
        with self.assertRaises(ValueError):
            moon_pilot.ista_decide(model, ['text'] * 5)
        model.http.assert_not_called()

    def test_ista_game_keeps_running_during_move_then_drains_on_exit(self):
        started, release = Event(), Event()
        def move(*args):
            started.set()
            if not release.wait(3):
                raise TimeoutError
            return 'J'

        link = Mock()
        link.request.side_effect = move
        a = moon.Arcade(link=link)
        a.key(' ')
        with patch.object(moon, 'pilot') as ssh, ExitStack() as peers:
            try:
                self.assertEqual(a.connected_frame(peers, False, 0, False), 'play')
                self.assertTrue(started.wait(2))
                link.request.assert_called_once_with('move', a.match.forecast(a.delay))
                a.key('d')
                self.assertEqual(a.connected_frame(peers, False, .2, False), 'play')
                self.assertEqual(link.request.call_count, 1)
                self.assertFalse(a.key('q'))
            finally:
                release.set()
        ssh.assert_not_called()
        self.assertIsNone(a.proc.pending)
        self.assertEqual(a.match.red.jump, 0)

    def test_ista_busy_resamples_then_updates_pilot_name(self):
        link = Mock()
        link.request.side_effect = ['~', 'J']
        a = moon.Arcade(link=link)
        a.key(' ')
        with ExitStack() as peers:
            a.connected_frame(peers, False, 1, False)
            a.proc.pending.result(timeout=2)
            self.assertIn('ISTA BUSY', a.connected_frame(peers, False, 1.01, False))
            a.key(' ')
            a.connected_frame(peers, False, 1.10, False)
            a.proc.pending.result(timeout=2)
            self.assertEqual(link.request.call_args.args[1][1], 0)
            self.assertEqual(a.connected_frame(peers, False, 1.65, False), 'play')
            self.assertEqual(a.pilot, 'ISTA  ·  550 ms')
            self.assertEqual(a.match.red.jump, 1)

    def test_ista_link_failure_is_fatal_even_during_exit(self):
        link = Mock()
        link.request.side_effect = ConnectionError('Lost SSH')
        with self.assertRaisesRegex(ConnectionError, 'Reopen ga1a'), moon.IstaPilot(link) as pilot:
            pilot.submit([2, 0, 0, 10, 9])
        link.request.assert_called_once()

    def test_ista_rejects_malformed_moves_and_consumes_peer_errors(self):
        link = Mock()
        link.request.side_effect = ['JUMP', '', None, 'JS', ValueError('rejected')]
        with moon.IstaPilot(link) as pilot:
            for expected in ['-', '-', '-', '-', '!']:
                pilot.submit([2, 0, 0, 10, 9])
                with self.assertRaises(RuntimeError):
                    pilot.submit([2, 0, 0, 10, 9])
                with self.assertRaises(ValueError) if expected == '!' else nullcontext():
                    pilot.pending.result(timeout=2)
                self.assertEqual(pilot.receive(), expected)

    def test_pilot_advice_tracks_flight_time_and_available_slides(self):
        prompt = moon_pilot.prompt
        self.assertIn('Jump over',prompt([2,0,0,13,25]))
        self.assertNotIn('Jump over',prompt([2,0,0,13,114]))
        self.assertIn('Slide under',prompt([2,2,0,44,13]))
        self.assertIn('Slide to fire low',prompt([2,-1,0,15,-1]))
        self.assertNotIn('S slide forward',prompt([2,-1,1,15,-1]))
        self.assertNotIn('B slide back',prompt([2,-1,-1,15,-1]))

    def test_single_move_only(self):
        runtime = Mock()
        runtime.session.return_value = {'model_port':8094}
        runtime.get.return_value = [{'is_processing':False}]
        state = [2,2,0,1,10]

        def reply(text):
            yield b'data: {"choices":[{"delta":{"content":"**"}}]}'
            yield b'data: '+json.dumps({'choices':[{'delta':{'content':text}}]}).encode()

        for text,want in [(' B','B'),('D','-'),('A;','-'),('JUMP','-'),('\x1b[5m','-')]:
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
        proc = Mock()
        proc.poll.return_value = None
        proc.stdout.readline.side_effect = [b'~\n', b'B\n']
        with patch.object(moon.select,'select',return_value=([proc.stdout],[],[])):
            self.assertEqual(a.update(proc,0,False),'play')
            self.assertEqual(a.update(proc,.01,False),'play')
            self.assertEqual(a.update(proc,.05,False),'play')
            proc.stdin.write.assert_called_once()
            a.key(' ')
            self.assertEqual(a.update(proc,.10,False),'play')
            self.assertEqual(json.loads(proc.stdin.write.call_args.args[0])[1],0)
            with patch.object(moon.select,'select',return_value=([],[],[])):
                self.assertEqual(a.update(proc,.65,False),'play')
            self.assertEqual(a.update(proc,.7,False),'play')
            self.assertTrue(a.match.red.slide)
            self.assertEqual(a.busy_checks,0)

    def test_slot_race_and_gateway_errors_are_distinct(self):
        runtime = Mock()
        runtime.session.return_value = {'model_port':8094}
        runtime.get.return_value = [{'is_processing':False}]
        state = json.dumps([2,2,0,1,10])
        for reason, expected in [('Model busy. Try again when it is idle.', '~'),
                                 ('Gateway unavailable. Check /status.', '!')]:
            with patch.object(terminal, 'request', side_effect=terminal.Unavailable(reason)):
                self.assertEqual(moon_pilot.response(runtime, terminal, state, False), expected)

    def test_backslide_survives_lost_peer_and_s_is_only_a_pilot_move(self):
        a = moon.Arcade()
        for key in ' a ':
            a.key(key)
        advance(a.match, 4)
        a.match.lives, a.match.score = 3, 8
        blue = a.match.blue
        self.assertTrue(blue.slide)
        self.assertEqual(blue.slide_dir, -1)
        original = vars(blue).copy()
        lost, live = Mock(), Mock()
        lost.poll.return_value = live.poll.return_value = None
        lost.stdout.readline.return_value = b''
        live.stdout.readline.return_value = b'S\n'
        with ExitStack() as peers, patch.object(moon, 'pilot', side_effect=[
                nullcontext(lost), nullcontext(live)]) as connect, patch.object(
                moon.select, 'select', return_value=([1], [], [])):
            a.connected_frame(peers, False, 1, False)
            for t in (1.1, 1.3, 1.7):
                self.assertEqual(a.connected_frame(peers, False, t, False), 'RECONNECTING')
                for key in ('s', 'S', '\x1b[B', '\x1bOB'):
                    self.assertTrue(a.key(key))
                self.assertFalse(a.match.red.slide)
            self.assertEqual(connect.call_count, 2)
            live.stdin.write.assert_called_once_with(json.dumps(a.match.forecast(a.delay)).encode()+b'\n')
            self.assertEqual(a.connected_frame(peers, False, 1.8, False), 'play')
            self.assertTrue(a.match.red.slide)
            self.assertEqual(vars(a.match.blue), original)
            self.assertEqual((a.match.lives, a.match.score), (3, 8))
            for key in '/Stop':
                self.assertTrue(a.key(key))
            self.assertFalse(a.key('\r'))

    def test_two_dead_connections_wait_for_retry(self):
        a = moon.Arcade()
        dead = Mock()
        dead.poll.return_value = 255
        with ExitStack() as peers, patch.object(moon, 'pilot', return_value=nullcontext(dead)) as connect:
            self.assertEqual(a.connected_frame(peers, False, 0, False), 'RECONNECTING')
            for t in (.6, 5, 10):
                self.assertIn('LINK LOST  ·  R retry', a.connected_frame(peers, False, t, False))
                for key in 'sSd aw':
                    self.assertTrue(a.key(key))
                self.assertTrue(a.intro)
            self.assertEqual(connect.call_count, 2)
            dead.poll.return_value = None
            a.key('R')
            self.assertEqual(a.connected_frame(peers, False, 11, False), 'intro')
            self.assertEqual(connect.call_count, 3)
            self.assertFalse(a.key('\x1b'))

    def test_timeout_retries_once_then_waits_for_fresh_move_on_r(self):
        a = moon.Arcade()
        a.key(' ')
        proc = Mock()
        proc.poll.return_value = None
        with ExitStack() as peers, patch.object(moon, 'pilot', return_value=nullcontext(proc)), patch.object(
                moon.select, 'select', return_value=([], [], [])) as ready:
            a.connected_frame(peers, False, 0, False)
            self.assertEqual(a.connected_frame(peers, False, 8.1, False), 'RECONNECTING')
            a.connected_frame(peers, False, 9, False)
            self.assertIn('MOVE TIMED OUT', a.connected_frame(peers, False, 17.1, False))
            self.assertEqual(proc.stdin.write.call_count, 2)
            a.key('r')
            self.assertEqual(a.connected_frame(peers, False, 18, False), 'RECONNECTING')
            proc.stdout.readline.return_value = b'J\n'
            ready.return_value = ([proc.stdout], [], [])
            self.assertEqual(a.connected_frame(peers, False, 18.3, False), 'play')
            self.assertTrue(a.match.red.jump)
            self.assertFalse(a.reconnecting)

    def test_sustained_busy_or_failed_moves_yield_in_arena(self):
        for reply, limit, label in [(b'~\n', 15, 'QWEN4 BUSY'), (b'-\n', 4, 'NO VALID MOVE'),
                                    (b'!\n', 4, 'GATEWAY UNAVAILABLE')]:
            a = moon.Arcade()
            a.key(' ')
            proc = Mock()
            proc.poll.return_value = None
            proc.stdout.readline.return_value = reply
            with ExitStack() as peers, patch.object(moon, 'pilot', return_value=nullcontext(proc)), patch.object(
                    moon.select, 'select', return_value=([proc.stdout], [], [])):
                for i in range(limit):
                    a.connected_frame(peers, False, i, False)
                    mode = a.connected_frame(peers, False, i+.01, False)
                    if reply == b'~\n' and i < limit-1:
                        self.assertIn('RETRYING', mode)
                self.assertIn(label+'  ·  R retry', mode)
                self.assertEqual(a.connected_frame(peers, False, 30, False), mode)
                self.assertEqual(proc.stdin.write.call_count, limit)
                self.assertFalse(a.key('q'))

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
