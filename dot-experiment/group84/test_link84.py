import json
from pathlib import Path
import shlex
import tempfile
import unittest

import link
from test_group84 import log


class Link84(unittest.TestCase):
    def test_dispatch(self):
        base = 'guards\nplan14<<<1,64,0,stream>>>();\n'+link.CONTROL+'args);\nfallback'
        out = link.once(base, link.CONTROL, link.CANDIDATE)
        self.assertEqual(out.replace(link.CANDIDATE, link.CONTROL), base)
        self.assertEqual(out.count('GA1A_GROUP84 rows=4'), 1)
        self.assertIn('grouped84<4, 8, 2, 2, 0><<<dim3(32, 8, 5), dim3(32, 4), 0, stream>>>(', out)
        for src in (out, base+base):
            with self.assertRaises(ValueError):
                link.once(src, link.CONTROL, link.CANDIDATE)

    def test_commands(self):
        out = link.HERE/'full'
        base, stripe = map(shlex.quote, map(str, (link.BASE, link.STRIPE)))
        text = (f'nvcc -I{base} -arch=sm_87 -DGGML_CUDA_USE_GRAPHS -c mmvq.cu -o mmvq.o\n'
                f'ld -o {base}/candidate.so {stripe} keep.o {base}/mmvq.o')
        cc, ld = link.commands(text, out)
        self.assertEqual(cc[1], '-I'+str(out))
        self.assertEqual(ld, ['ld','-o',str(out/'candidate.so'),str(link.STRIPE),'keep.o',str(out/'mmvq.o')])
        for old in ('sm_87', 'GGML_CUDA_USE_GRAPHS', stripe, 'candidate.so', '-I'+base, base+'/mmvq.o'):
            with self.assertRaises(ValueError):
                link.commands(text.replace(old, 'unexpected'), out)

    def test_probe_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            results = Path(directory)
            for name in ('build.exit','probe.exit','exit'):
                (results/name).write_text('0\n')
            (results/'probe.log').touch()
            for raw in (log(), log((1,40,0))):
                (results/'probe.txt').write_text(raw)
                (results/'score.json').write_text(json.dumps(link.score(raw)))
                if raw == log():
                    link.qualify(results)
                    for name in ('build.exit','probe.exit','exit','probe.log','score.json'):
                        original = (results/name).read_text()
                        (results/name).write_text('1')
                        with self.assertRaises(ValueError):
                            link.qualify(results)
                        (results/name).write_text(original)
                else:
                    with self.assertRaises(ValueError):
                        link.qualify(results)
