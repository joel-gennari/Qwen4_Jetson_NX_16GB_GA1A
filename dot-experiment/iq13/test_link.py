from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import link


class Link(unittest.TestCase):
    def test_only_requested_dispatch(self):
        fallback = link.ANCHOR+' args);\n    } else { generic(); }'
        prefix = 'clustered2048<4,1,2>();\n'
        source = prefix+fallback
        for n in (4,5):
            result = link.dispatch(source, {n:(4,2,2)})
            self.assertTrue(result.startswith(prefix))
            self.assertTrue(result.endswith(fallback))
            self.assertIn(f'dim3(64, nchannels_dst, {n}), dim3(32, 4)', result)
            self.assertIn(f'ncols_dst == {n}', result)
            self.assertNotIn(f'ncols_dst == {9-n}', result)
            self.assertEqual(result.count('iq1_gate<4, 2, 2>'), 1)
            for guard in ['type == GGML_TYPE_IQ1_M','fusion.gate && !fusion.shared_up',
                          '!fusion.x_bias && !fusion.gate_bias','!fusion.x_scale && !fusion.gate_scale',
                          'GGML_GLU_OP_SWIGLU','ncols_x == 2048','nrows_x == 512',
                          'nchannels_dst == 8','nchannels_y.z == 1','warp_size == 32']:
                self.assertIn(guard,result)
        for layouts in [{}, {3:(4,2,2)}, {5:(3,2,2)}]:
            with self.assertRaises(ValueError):
                link.dispatch(source,layouts)
        for bad in [prefix,source*2]:
            with self.assertRaises(ValueError):
                link.dispatch(bad,{4:(4,2,2)})

    def test_stack(self):
        roots = Path('f'),Path('c'),Path('out')
        f = 'nvcc -If -arch=sm_87 -c mmvq.cu -o mmvq.o\nold'
        c = 'ignore\nld -o c/candidate.so c/mmq-few.o other.o f/mmvq.o'
        cc,ld = link.commands(f,c,*roots)
        self.assertEqual(cc[1], '-Iout')
        self.assertEqual(ld,['ld','-o','out/candidate.so','c/mmq-few.o','other.o','out/mmvq.o'])
        for bad in ['c/mmq-few.o','f/mmvq.o','c/candidate.so']:
            with self.assertRaises(ValueError):
                link.commands(f,c.replace(bad,'unexpected'),*roots)
        with self.assertRaises(ValueError):
            link.commands(f.replace('sm_87','other'),c,*roots)

    def test_pinned_receipt(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            obj,receipt,commands = (root/name for name in ('mmvq.o','qualification.txt','commands.txt'))
            obj.write_bytes(b'\xff')
            receipt.write_text(link.digest(obj)+'  mmvq.o\n')
            commands.write_text('nvcc')
            args = root,link.digest(receipt),link.digest(commands)
            self.assertEqual(link.verify_base(*args),'nvcc')
            for f in [obj,receipt,commands]:
                old = f.read_bytes()
                f.write_bytes(old+b' ')
                with self.assertRaises(ValueError):
                    link.verify_base(*args)
                f.write_bytes(old)

    def test_probe_reconstruction(self):
        original = 'tokens = 4\ntemplate<ggml_type type, class X, bool up>'
        with TemporaryDirectory() as folder, patch.object(link,'reference',return_value='ref'):
            bench = Path(folder)
            inputs = {'fast.cuh':'fast','up.cuh':'ref',
                      'probe.cu':'tokens = 5\n'+(link.HERE/'probe.inc').read_text()}
            for name,text in inputs.items():
                (bench/name).write_text(text)
            self.assertEqual(link.probe_header(bench,original,'src','fast'),'fast')
            for name,text in inputs.items():
                (bench/name).write_text(text+'changed')
                with self.assertRaises(ValueError):
                    link.probe_header(bench,original,'src','fast')
                (bench/name).write_text(text)
