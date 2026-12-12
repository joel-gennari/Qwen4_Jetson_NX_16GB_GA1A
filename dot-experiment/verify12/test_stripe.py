import unittest

import build
import score


class StripeTests(unittest.TestCase):
    def test_copy_coverage(self):
        for pitch, _ in build.VARIANTS:
            written = []
            for warp in range(4):
                for lane in range(32):
                    for step in range(9):
                        r = 4*warp + lane//8
                        byte = 16*(lane%8) + step*128
                        written.append((r*1152 + byte, r*pitch + byte))
            self.assertEqual(sorted(written), [(r*1152+b, r*pitch+b)
                                              for r in range(16) for b in range(0,1152,16)])

    def test_driver(self):
        src = (build.T5/'probe.cu').read_text()
        fixture = build.probe(src)
        self.assertEqual(fixture.count('stripe2048<'), 4)
        self.assertIn('single2048<4>', fixture)
        self.assertIn('launch(0,n)', fixture)
        self.assertIn('launch(m,4)', fixture)
        with self.assertRaises(ValueError):
            build.probe(src.replace('launch(-1,n)', 'launch(0,n)'))

    def test_scores(self):
        data = ''.join(f'OK rows {n} parity four stripes\n' +
                       f'{n} 100 98 99 102 97\n'*20 for n in score.SHAPES) + 'complete\n'
        self.assertEqual(score.qualified(score.score(data)), [1, 2, 4])
        self.assertEqual(score.qualified(score.score(data.replace('65536 100 98', '65536 100 110'))), [2, 4])
        for bad in ('nan', '0', '-1', 'inf', '1 1', ''):
            with self.assertRaises(ValueError):
                score.score(data.replace('98', bad, 1))
        for bad in (data.replace('OK', 'FAIL', 1), data + 'extra', data[:-3]):
            with self.assertRaises(ValueError):
                score.score(bad)


class StripeLinkTests(unittest.TestCase):
    def test_pick_slowest_shape_margin(self):
        from link import choose
        rows = [(100, 98, 97, 101, 99), (100, 90, 97, 101, 95), (100, 97, 97, 101, 90)]
        self.assertEqual(choose(rows), 2)
        with self.assertRaises(ValueError):
            choose(rows[:2] + [(100, 100, 100, 100, 100)])

    def test_guarded_dispatch(self):
        from link import dispatch
        text = (build.T5/'build.py').read_text()
        changed = dispatch(text, 1168, 2)
        self.assertIn('if (ne1==4)', changed)
        self.assertIn('18688, stream', changed)
        self.assertIn('stripe2048<1168,2>', changed)
        self.assertIn('single2048<4>', changed)
        with self.assertRaises(ValueError):
            dispatch(text+text, 1168, 2)

    def test_link_outputs(self):
        from link import T11, MMQ, HERE, commands
        text = (f'nvcc sm_87 -I{T11} -c mmvq.cu -o mmvq.o\n'
                f'g++ -o {T11}/candidate.so {T11}/mmvq.o {MMQ}/mmq-few.o')
        cc, ld = commands(text, HERE, HERE/'down.o')
        self.assertEqual(cc[-4:], ['-c', 'mmq-few.cu', '-o', 'mmq-few.o'])
        self.assertEqual(ld[2:], [str(HERE/name) for name in ('candidate.so', 'down.o', 'mmq-few.o')])
        with self.assertRaises(ValueError):
            commands(text.replace('sm_87', 'sm_89'), HERE, HERE/'down.o')

    def test_qualified_down(self):
        from link import check_down, digest, Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            path = Path(directory)
            names = ('candidate.so', 'mmvq.cu', 'mmvq.o', 'packed.cuh')
            for name in names:
                (path/name).write_bytes(b'dummy')
            (path/'qualification.txt').write_text(''.join(
                digest(path/name)+'  '+name+'\n' for name in names))
            check_down(path)
            (path/'mmvq.o').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                check_down(path)
