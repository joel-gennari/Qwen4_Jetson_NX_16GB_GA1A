from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from horizonkv.window import run_idle


class Window(unittest.TestCase):
    def exercise(self, busy=False, fail=False):
        events = []

        @contextmanager
        def lock(path):
            events.append("hold " + path.name)
            try:
                yield
            finally:
                events.append("release " + path.name)

        def stop():
            if busy:
                raise RuntimeError("busy")
            events.append("stop")

        resident = SimpleNamespace(lock=lock, h=SimpleNamespace(STATE=Path(".")), SWITCH="switch",
                                   s=SimpleNamespace(ROOT=Path(".")), attach=Mock(), stop_idle=stop,
                                   start=lambda: events.append("restore"), main=events.append,
                                   environment_clear=Mock())
        with TemporaryDirectory() as d, patch("horizonkv.window.subprocess.run") as run:
            if fail:
                run.side_effect = RuntimeError("guard")
            try:
                run_idle(resident, Path(d), {}, "monitor", {"check": ["fixture"]}, ["check"])
            except RuntimeError as exc:
                self.assertEqual(str(exc), "busy" if busy else "guard")
            self.assertEqual(run.call_count, 0 if busy else 1)
        return events

    def test_busy_does_not_restart(self):
        self.assertEqual(self.exercise(busy=True), ["hold switch", "release switch"])

    def test_restore_after_success_or_guard(self):
        for fail in (True, False):
            self.assertEqual(self.exercise(fail=fail), [
                "hold switch", "stop", "hold lock", "release lock", "restore", "status", "release switch"])
