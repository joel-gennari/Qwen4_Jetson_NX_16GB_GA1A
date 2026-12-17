from pathlib import Path
import subprocess
import tempfile
import unittest

from jetson.ista101 import bundle, link
from jetson.ista99.link import checked


class Gate(unittest.TestCase):
    def test_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'lab'
            bundle.build(out)
            script = (out/'run').read_text()
            subprocess.run(['bash','-n',out/'run'], check=True)
            trial = (out/'trial.py').read_text()
            compile(trial, 'trial.py', 'exec')
            self.assertIn("GPU = ROOT/'ista99/full'",trial)
            self.assertIn("if extra != ['iq3s mode=7']",trial)
            self.assertIn("['IQ2_XS mode=5'] if mode == 'new' else []",trial)
            for item in ('flock -n 9','trap restore EXIT','start 9>&-',link.RECEIPT):
                self.assertIn(item,script)
            self.assertEqual(script.count('\narm '),6)
            self.assertEqual(script.count('tune/monitor.py'),3)
            checked(out/'gate100.cuh',link.GATE)

    def test_original_path_survives(self):
        guard = '''    if (ids_d && fusion && fusion->gate && fusion_local.gate && src0->type == GGML_TYPE_IQ2_XXS &&
            fusion->gate->type == GGML_TYPE_IQ2_XXS && fusion_local.glu_op == GGML_GLU_OP_SWIGLU &&
            ggml_cuda_info().devices[ctx.device].warp_size == 32) {
        // Two 66-byte blocks
    }'''
        original = '#include "iq3.cuh"\n'+guard
        new = link.dispatch(original)
        self.assertTrue(new.endswith(guard))
        self.assertIn('cc == 870',new)
        self.assertIn('gate100<4,6,2,1,0,4><<<dim3(16,40),dim3(32,4)',new)
        self.assertEqual(new.count('GGML_GLU_OP_SWIGLU'),2)
        with self.assertRaises(ValueError):
            link.dispatch(new)

    def test_previous_winner_as_control(self):
        import json
        import shutil
        from jetson.ista99.report import LAB
        from jetson.ista101.report import report
        old = LAB.parent/'lab-99/ista99/pairs'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'example/pairs'
            shutil.copytree(old,root)
            with self.assertRaisesRegex(ValueError, 'header'):
                report(root)
            with (root/'qualification.txt').open('a') as f:
                f.write(f'{link.GATE}  {link.NAME}.cuh\n')
            for i,mode in enumerate(bundle.previous.MODES):
                path = root/f'{i}.json'
                cfg = json.loads(path.read_text())
                cfg.update(gates=bundle.GATES[mode=='new'],extra=['iq3s mode=7'])
                cfg['loaded'][0] = ('example' if mode=='new' else 'ista99')+'/full/candidate.so'
                path.write_text(json.dumps(cfg))
            self.assertTrue(report(root)['retain_isolated'])
            cfg['gates'] = []
            path.write_text(json.dumps(cfg))
            with self.assertRaisesRegex(ValueError,'libraries'):
                report(root)
