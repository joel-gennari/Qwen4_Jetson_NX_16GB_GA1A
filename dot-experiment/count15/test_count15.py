from hashlib import sha256
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import client
import instrument


def log(rounds=2):
    host = b'qwen4_route=coding\nq4_host15 pair_routes\nq4_host15 plan14\n'
    return host + b''.join(f'q4_entry15 {k} {i}\n'.encode() for k,n in enumerate((24,24,32,32))
                           for i in range(n*rounds))


class TestCounts(unittest.TestCase):
    def test_stock(self):
        result = client.parse(log(198),198)
        self.assertTrue(result['passed'])
        self.assertEqual(result['entries'],dict(pair_routes=4752,reuse_down=4752,plan14=6336,grouped15=6336))

    def test_reject_incomplete_or_duplicated_markers(self):
        raw = log()
        for change in (b'',b'q4_entry15 1 15\n',b'q4_entry15 0 14\n'):
            result = client.parse(raw.replace(b'q4_entry15 1 14\n',change),2)
            self.assertFalse(result['passed'])
        anomaly = client.parse(log(198).replace(b'q4_entry15 1 999\n',b''),198)
        self.assertFalse(anomaly['passed'])
        self.assertFalse(anomaly['contiguous'])
        self.assertEqual(anomaly['entries']['reuse_down'],4751)

    def test_reject_missing_replay(self):
        for bad in [log().replace(b'q4_host15 pair_routes\n',b''),
                    log()+47*b'q4_host15 pair_routes\n']:
            self.assertFalse(client.parse(bad,2)['passed'])
        for bad in [log()+b'q4_host15 unexpected\n', log()[:-1], log().replace(b'coding',b'edits')]:
            with self.assertRaises(ValueError):
                client.parse(bad,2)

    def test_reference(self):
        check = client.reference()
        ref = check.__globals__['REFERENCE']['stock']
        self.assertEqual(ref['draft_n'],792)
        timings = {k:v for k,v in ref.items() if k!='sha256'}
        row = dict(case='stock',finish='stop',timings=dict(cache_n=0,**timings),answer='synthetic')
        with patch.dict(ref,sha256=sha256(b'synthetic').hexdigest()):
            self.assertEqual(check(row),198)
            for bad in [dict(row,answer='changed'),dict(row,finish='length'),
                        dict(row,timings=dict(row['timings'],cache_n=1)),
                        dict(row,timings=dict(row['timings'],draft_n_accepted=621))]:
                with self.assertRaises(ValueError):
                    check(bad)

    def test_no_added_launch_or_barrier(self):
        self.assertEqual(instrument.NAMES,client.NAMES)
        header = ''.join(f'static __global__ void {k}() {{\n    if (skip) return;\n}}\n'
                         for k in instrument.NAMES)
        launch = ''.join(f'        {k}<<<1, 64, 0, stream>>>(args);\n' for k in instrument.NAMES)
        new,host = instrument.patch(header,launch)
        self.assertEqual(new.count('atomicAdd('),4)
        self.assertEqual(new.count('printf('),4)
        self.assertEqual(host.count('q4_host15'),2)
        for i,k in enumerate(instrument.NAMES):
            body = new.split('void '+k+'() {')[1].split('return;')[0]
            self.assertIn(f'atomicAdd(q4_entries15+{i}, 1u)',body)
            for name in ['threadIdx.x','threadIdx.y','threadIdx.z','blockIdx.x','blockIdx.y','blockIdx.z']:
                self.assertIn(name,body)
            new = new.replace(instrument.entry(i),'')
        self.assertEqual(new,instrument.DECL+header)
        self.assertEqual(''.join(x for x in host.splitlines(True) if 'q4_host15' not in x),launch)
        for changed in [header*2,header.replace('plan14','other'),new]:
            with self.assertRaises(ValueError):
                instrument.patch(changed,launch)

    def test_guard(self):
        run = Path(__file__).parent/'run'
        subprocess.run(['bash','-n',run],check=True)
        body = run.read_text()
        self.assertLess(body.index('--preflight'),body.index('source "$d/isolate"'))
        self.assertEqual(body.count('tune/monitor.py'),2)
