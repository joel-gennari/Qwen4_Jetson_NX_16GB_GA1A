"""Exercise the status check on synthetic standard and Super mode tables."""
import subprocess
from unittest import TestCase
from unittest.mock import Mock, patch

import power
import server

STANDARD = """NV Power Mode: MAXN
0
918000000
918000000
306000000 408000000 612000000 918000000
240
< POWER_MODEL ID=0 NAME=MAXN >
TPC_POWER_GATING TPC_PG_MASK 240
GPU MAX_FREQ -1
< POWER_MODEL ID=1 NAME=10W >
TPC_POWER_GATING TPC_PG_MASK 252
GPU MAX_FREQ 612000000
< POWER_MODEL ID=3 NAME=25W >
TPC_POWER_GATING TPC_PG_MASK 240
GPU MAX_FREQ 408000000
"""


class PowerStatus(TestCase):
    def test_active_table_only(self):
        info = power.parse(STANDARD)
        self.assertEqual(info['mode'], 'MAXN')
        self.assertEqual(info['ceiling'], '918 MHz')
        self.assertEqual(info['same_mask'], ['MAXN', '25W'])
        self.assertIn('25W · 408 MHz', info['modes'])
        self.assertIn('Super is absent', str(info['notes']))
        self.assertIn('locked clocks', str(info['notes']))
        self.assertIn('unavailable', info['thermal'])
        self.assertIn('unconfirmed', info['thermal'])

    def test_temperature_snapshot(self):
        text = STANDARD.replace('240\n<', '240\ntj-thermal 49500\ngpu-thermal 47687\nfan-active\n<', 1)
        self.assertEqual(power.parse(text)['thermal'], 'Junction 49.5 °C · GPU 47.7 °C · Fan controller active')

    def test_super_table_id_zero_has_different_meaning(self):
        text = STANDARD.replace('MAXN', 'MAXN_SUPER').replace('918000000', '1173000000')
        text += '''< POWER_MODEL ID=4 NAME=40W >
TPC_POWER_GATING TPC_PG_MASK 240
GPU MAX_FREQ 1173000000
'''
        info = power.parse(text)
        self.assertEqual(info['mode'], 'MAXN_SUPER')
        self.assertEqual(info['ceiling'], '1173 MHz')
        self.assertEqual(info['same_mask'], ['MAXN_SUPER', '25W', '40W'])
        self.assertNotIn('Super is absent', str(info['notes']))

    @patch.object(subprocess, 'run')
    def test_read_only_and_sanitized_errors(self, run):
        run.return_value.stdout = STANDARD
        power.read(remote=True)
        self.assertEqual(run.call_args.args[0], power.SSH)
        self.assertEqual(run.call_args.kwargs['input'], power.PROBE)
        self.assertIn('/usr/sbin/nvpmodel -q', power.PROBE)
        self.assertNotIn('sudo', power.PROBE)
        for text in ('', STANDARD.replace('240','252',1), STANDARD.replace('NAME=MAXN','NAME=OTHER')):
            run.return_value.stdout = text
            with self.assertRaises(RuntimeError):
                power.read()
        run.side_effect = subprocess.TimeoutExpired('private', 10)
        with self.assertRaises(RuntimeError) as failure:
            power.read()
        self.assertNotIn('private', str(failure.exception))

    def test_only_explicit_reads(self):
        reader = Mock(return_value=power.parse(STANDARD))
        chat = server.Chat(None, reader)
        rows = []
        self.assertTrue(chat.state()['power_status'])
        chat.action(dict(op='preview', question='Status', mode='off'), rows.append)
        for data in (dict(op='power_status', mode='40W'), dict(op='power_set')):
            with self.assertRaises(ValueError):
                chat.action(data, rows.append)
        reader.assert_not_called()
        chat.action(dict(op='power_status'), rows.append)
        reader.assert_called_once_with()
        self.assertEqual(rows[-1]['power']['mode'], 'MAXN')
        self.assertEqual(chat.history, [])
        with self.assertRaises(ValueError):
            server.Chat(None).action(dict(op='power_status'), rows.append)

    def test_snapshot_available_during_generation(self):
        import json
        import threading
        import urllib.request
        with server.serve(None, power_reader=lambda: power.parse(STANDARD)) as http:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                req = urllib.request.Request(http.origin + '/api', b'{"op":"power_status"}',
                                             {'Origin':http.origin, 'X-Session':http.key})
                with http.chat.lock, server.local.open(req, timeout=3) as response:
                    self.assertEqual(json.load(response)['power']['mode'], 'MAXN')
                with http.chat.power_lock, server.local.open(req, timeout=3) as response:
                    self.assertIn('error', json.load(response))
            finally:
                http.shutdown()
