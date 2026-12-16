from hashlib import sha256
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from jetson.load86 import bundle, sample


class TestSampling(unittest.TestCase):
    def test_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'replay'
            bundle.build(out)
            for name in ('run', 'session'):
                subprocess.run(['bash', '-n', out/name], check=True)
            self.assertIn('"$d/sample.py"', (out/'session').read_text())
            entries = (out/'manifest').read_text().splitlines()
            for path in out.iterdir():
                if path.name != 'manifest':
                    target = f'  replay/{path.name}'
                    self.assertEqual([line for line in entries if line.endswith(target)],
                                     [sha256(path.read_bytes()).hexdigest()+target])

    def test_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            gpu = Path(tmp)/'clock'
            gpu.write_text('918000000\n')
            dest = Path(tmp)/'stream'
            with patch.object(sample, 'GPU', gpu), patch.object(sample, 'monotonic', return_value=1.25):
                sample.record(StringIO('GR3D_FREQ 98%\n'), dest)
            self.assertEqual(dest.read_text(), '1.25 918000000 GR3D_FREQ 98%\n')


class TestReport(unittest.TestCase):
    def test_input_rail_and_activity(self):
        from jetson.load86.report import read_samples
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'samples'
            line = '1.0 918000000 GR3D_FREQ 94% VDD_IN 17000mW/15100mW\n'
            path.write_text(line)
            self.assertEqual(read_samples(path), [(1, 94, 918, 17000)])
            for bad in (line+line, line.replace('94%', '101%'), line.replace('VDD_IN', 'VDD_SOC')):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    read_samples(path)

    def test_boundaries_and_gaps(self):
        from jetson.load86.report import summarize
        row = dict(first_s=1, wall_s=8)
        samples = [(i/4, 90 if 4 < i <= 32 else 10, 918, 17000) for i in range(40)]
        data = summarize(samples, [0, 8.001], row)
        self.assertEqual((data['intervals'], data['sum_pct']), (28, 28*90))
        for bad in (samples[:10], samples[:10]+samples[12:], samples[7:], samples[:-11]):
            with self.assertRaises(ValueError):
                summarize(bad, [0, 8.001], row)

    def test_active_time_weighting(self):
        from jetson.load86.report import pool
        def pair(seconds, load, power):
            row = dict(predicted_n=100, predicted_ms=seconds*1000)
            stats = dict(intervals=25, sum_pct=load*25, sum_mW=power*25,
                         min_MHz=918, max_MHz=918)
            return row, stats
        data = pool([pair(10, 50, 10000), pair(30, 100, 20000)])
        self.assertEqual(data['activity_pct'], 87.5)
        self.assertEqual(data['estimated_active_s'], 35)
        self.assertEqual(data['tokens_per_active_s'], round(200/35, 4))
        self.assertEqual(data['input_W'], 17.5)
        self.assertEqual(data['estimated_J_per_token'], 3.5)
