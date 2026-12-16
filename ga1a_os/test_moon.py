"""Synthetic arena checks, without a running model or access to user files."""
import json
import os
import random
import unittest
from unittest.mock import Mock, patch

from ga1a_os import moon, moon_pilot, terminal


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
        self.assertIn('DRAW',g.message)
        self.assertEqual(g.score,[0,0])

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
            self.assertEqual(g.score,[0,0])
            g.tick()
            self.assertEqual(g.score,[1,0])
            advance(g,65)
            self.assertEqual(g.score,[1,0])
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
        self.assertEqual(g.score,[1,0])

    def test_evasion(self):
        for height,keys,point in [(2,'s',0),(2,'w',0),(1,'s',1),(1,'ds',0),(0,'ds',1)]:
            g = moon.Match()
            g.lifts.clear()
            g.bolts.append(moon.Bolt(71,height,-1))
            advance(g,50)
            for key in keys:
                g.action(key)
            advance(g,35)
            self.assertEqual(g.score,[0,point],(height,keys))

    def test_no_crossing_over(self):
        g = self.game
        for key,bound in [('d',10),('a',0)]:
            for _ in range(9):
                g.action(key)
                advance(g,20)
            self.assertEqual(g.blue.advance,bound)

    def test_both_victories(self):
        for side in (0,1):
            a = moon.Arcade()
            a.intro = a.first = False
            g = a.match
            g.score[side] = 4
            g.lifts.clear()
            g.fire(g.red if side else g.blue)
            advance(g,200)
            self.assertEqual(g.winner,side)
            a.key('R')
            self.assertEqual(a.match.score,[0,0])
            self.assertTrue(a.first)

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
                    self.assertEqual(len(rows),18)
                    self.assertIn('/stop',rows[0])
                    self.assertNotIn('\x1b',''.join(rows))
                    self.assertEqual({composer.cells(r) for r in rows},{min(cols-1,140)})
            self.assertIn('Enlarge',moon.render(self.game,os.terminal_size((54,24)),'play')[0])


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
            self.assertEqual(moon_pilot.decide(runtime,terminal,state),'-')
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
