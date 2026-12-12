"""Offline checks for five-position dispatch, build isolation and parity gates."""
from pathlib import Path
import unittest

from build import commands, dispatch
from score import score, qualified


def fixture():
    lines = []
    for name, count, time in [('gate',40960,90), ('xs',163840,99), ('s',163840,101)]:
        lines.append(f'parity {name} {count}')
        lines.extend(f'timing {name} {r} 100 {time if r else 300}' for r in range(20))
    return '\n'.join(lines+['complete'])+'\n'


class FivePositions(unittest.TestCase):
    def test_screen(self):
        self.assertEqual(qualified(score(fixture())), ['gate','xs'])
        for old, new in [('parity gate 40960','parity gate 0'), ('timing xs 0','timing xs 1'),
                         ('100 99','nan 99'), ('100 90','100 0'), ('100 101','100 inf'),
                         ('complete',''), ('complete','complete\nextra')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                score(fixture().replace(old, new, 1))

    def test_dispatch(self):
        src = """                if (ncols_dst >= 2 && ncols_dst <= 4) {
                    launch(t7_down<type, false>);
                }
        if (fusion.gate && !fusion.shared_up && !fusion.x_bias &&
            ncols_dst >= 2 && ncols_dst <= 4) {
            launch(fused2048<true>);
        }
"""
        out = dispatch(src, ['xs','gate'])
        self.assertEqual(out.count('ncols_dst == 5'), 2)
        self.assertIn('ncols_dst == 5 && (type == GGML_TYPE_IQ2_XS)', out)
        self.assertEqual(out.count('ncols_dst >= 2 && ncols_dst <= 4'), 2)
        self.assertIn('fused2048_five<true>', out)
        self.assertIn('t7_down_five<type, false>', out)
        self.assertNotIn('fused2048_five', dispatch(src,['s']))
        self.assertNotIn('t7_down_five', dispatch(src,['gate']))
        with self.assertRaises(ValueError):
            dispatch(src+src,['gate'])

    def test_isolated_link(self):
        text = ('nvcc sm_87 -Ibase -c mmvq.cu -o mmvq.o\n'
                'g++ -shared -o base/candidate.so base/mmvq.o prior/mmq.o')
        cc, ld = commands(text, Path('base'), Path('new'))
        self.assertIn('-Inew', cc)
        self.assertEqual(ld[3:], ['new/candidate.so', 'new/mmvq.o', 'prior/mmq.o'])
        with self.assertRaises(ValueError):
            commands(text.replace('sm_87', 'sm_89'), Path('base'), Path('new'))
