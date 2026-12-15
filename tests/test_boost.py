"""Exercise real launcher branches with an inert stand-in server, offline."""
from os import environ
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class Boost(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.runtime = Path(work.name).resolve()
        for name in ('qwen4', 'serve', 'profile', 'profile.boost', 'profile.t7', 'profile.wide',
                     'profile.fast', 'profile.boost72', 'boost72.sha256', 'boost.sha256', 't7.sha256', 'fast.sha256'):
            shutil.copy(ROOT / 'jetson' / name, self.runtime)
        # macOS Bash 3.2 treats the empty MTP array as unset. The Jetson's Bash
        # supports it. Disable nounset only in this disposable copy of serve.
        if sys.platform == 'darwin':
            serve = self.runtime / 'serve'
            serve.write_text(serve.read_text().replace('set -euo pipefail', 'set -eo pipefail'))
        for name in ('router/r6/libllama-server-impl.so', 'coding-build/shortlist/libllama.so.1',
                     'models/Qwen4-35B-A3B-UD-IQ1_M-00001-of-00002.gguf', 'models/ple-IQ4_NL.gguf'):
            path = self.runtime / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        (self.runtime / 'llama.cpp/build/bin').mkdir(parents=True)
        for command, body in {
            'ss': 'exit 0',
            'pgrep': 'exit 1',
            'flock': 'exit 0',
            'curl': 'exit 1',
            'sleep': '/bin/sleep 0.02',
            'sha256sum': 'test "$1" = --quiet || exit 0; echo "$@" > checked; test -r "$3" && test ! -f reject',
            'llama.cpp/build/bin/llama-server':
                '''printf '%s\\n' "$LD_LIBRARY_PATH" "$QWEN4_BUILD" "$GGML_CUDA_GRAPH_CHUNK_SIZE" "$@" > launched''',
        }.items():
            path = self.runtime / command
            path.write_text('#!/bin/sh\n' + body + '\n')
            path.chmod(0o700)

    def launch(self, *selection):
        # The dummy server exits after writing its arguments, so health must fail.
        result = subprocess.run(['bash', './qwen4', 'start', *selection],
                                cwd=self.runtime, capture_output=True, text=True,
                                env=dict(environ, PATH=f"{self.runtime}:{environ['PATH']}"),
                                timeout=10)
        self.assertEqual(result.returncode, 1, result.stderr)
        return result

    def test_profiles(self):
        for profile, backend, depth, context, batch, manifest in (
            ('boost', 'group15/full', '4', '32768', '1024', 'boost'),
            ('boost72', 'down72/full', '4', '32768', '1024', 'boost72'),
            ('t7', 'round7/t7', '3', '32768', '1024', 't7'),
            ('wide', 'round7/t7', '3', '49152', '512', 't7'),
            ('fast', 'round6/t6', '3', '32768', '1024', 'fast'),
        ):
            with self.subTest(profile=profile):
                result = self.launch(profile)
                self.assertTrue((self.runtime / 'launched').exists(), result.stderr)
                self.assertEqual((self.runtime / 'profile').read_text(),
                                 (self.runtime / f'profile.{profile}').read_text())
                self.assertEqual((self.runtime / 'checked').read_text().strip(),
                                 f'--quiet -c {manifest}.sha256')
                paths, build, graph, *args = (self.runtime / 'launched').read_text().splitlines()
                (self.runtime / 'launched').unlink()
                libs = [f'dot-experiment/{backend}', 'tune/compact', 'router/r6']
                self.assertEqual(paths.split(':')[:5], [
                    str(self.runtime / 'coding-build/shortlist'), '/usr/local/cuda/lib64',
                    *[str(self.runtime / path) for path in libs]])
                pins = (self.runtime / f'{manifest}.sha256').read_text().splitlines()
                for pin in pins:
                    self.assertRegex(pin, r'^[0-9a-f]{64}  \S+$')
                expected = [f'{libs[0]}/libggml-cuda.so.1', 'tune/compact/libllama-common.so.1',
                            'router/r6/libllama-server-impl.so']
                self.assertEqual((build, graph), ('shortlist', '512'))
                options = dict(zip(args, args[1:]))
                for flag, value in (('-c', context), ('--port', '8094'), ('--host', '127.0.0.1'),
                                    ('-b', '1024'), ('-ub', batch), ('--spec-draft-n-max', depth),
                                    ('-md', 'models/dflash-Qwen4-35B-A3B-Q8_0.gguf'),
                                    ('--spec-type', 'ngram-simple,draft-dflash2')):
                    self.assertEqual(options.get(flag), value, flag)
                if profile in ('boost', 'boost72'):
                    template = 'contracts16/contract.jinja'
                    expected.extend([template, 'coding-build/shortlist/libllama.so.1'])
                    self.assertEqual(options.get('--chat-template-file'),
                                     str(self.runtime / template))
                else:
                    self.assertNotIn('--chat-template-file', args)
                self.assertCountEqual([p.split()[1] for p in pins], expected)
                self.assertIn(f"--{profile}) ssh jetson '~/qwen4/qwen4 start {profile}'",
                              (ROOT / 'Qwen4.command').read_text())

    def test_failed_check_keeps_last_selection(self):
        active = self.runtime / 'profile'
        self.assertEqual(active.read_text(), (self.runtime / 'profile.boost').read_text())
        previous = (self.runtime / 'profile.t7').read_text()
        active.write_text(previous)
        (self.runtime / 'reject').touch()
        for profile in ('boost','boost72'):
            self.assertIn('verification failed', self.launch(profile).stderr)
        self.assertEqual(active.read_text(), previous)
        self.assertFalse((self.runtime / 'launched').exists())
