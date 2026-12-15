"""Exercise the worker through independent CLI invocations against a loopback fixture."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_json(self, value):
        data = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        assert self.path == "/slots"
        self.send_json([dict(is_processing=self.server.busy, n_ctx=32768)])

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/v1/chat/completions/input_tokens":
            self.server.counted = data
            return self.send_json(dict(input_tokens=170))
        assert self.path == "/v1/chat/completions" and data == self.server.counted
        task = json.loads(data["messages"][-1]["content"])
        self.server.history.append(task)
        self.server.entered.set()
        if self.server.slow:
            self.server.release.wait(10)
            return
        text = {"flags.txt": "active", "label.txt": "revised"}[task["target"]]
        self.send_json(dict(choices=[dict(finish_reason="stop", message=dict(content=text))],
                            timings=dict(predicted_n=5, predicted_ms=140)))


def example():
    checks = [dict(id="flag", path="flags.txt", exact="active\n"),
              dict(id="name", path="label.txt", exact="revised\n")]
    return dict(goal="Publish the revised label.", rules=["Keep terminal newlines."],
                steps=[dict(id="flag", target="flags.txt", reads=[], needs=[],
                            checks=checks[:1], work="Activate the flag."),
                       dict(id="name", target="label.txt", reads=["flags.txt"], needs=["flag"],
                            checks=checks, work="Update the label for the new flag.")],
                integration=checks)


def check():
    result = {}
    with TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), Fake) as fake:
        home = Path(temp).resolve()
        root = home / "project"
        root.mkdir()
        flag = root / "flags.txt"
        label = root / "label.txt"
        (root / "unlisted.txt").write_text("untouched")
        fake.history, fake.slow, fake.busy = [], False, True
        fake.entered, fake.release = threading.Event(), threading.Event()
        threading.Thread(target=fake.serve_forever, args=(0.05,), daemon=True).start()
        cmd = [sys.executable, "-B", "-m", "ga1a_worker", "--state", str(home / "queue")]
        run = ["serve", "--port", str(fake.server_port), "--poll", "0.05"]

        def client(*args, fail=False, plan=None):
            p = subprocess.run([*cmd, *args], input=json.dumps(plan), capture_output=True,
                               text=True, timeout=8)
            assert p.returncode == int(fail), (args[0], p.returncode, p.stderr)
            return json.loads(p.stdout) if p.stdout else None

        def submit(*options):
            flag.write_text("off\n")
            label.write_text("old\n")
            return client("submit", "--workspace", str(root), "--allow-read",
                          *options, plan=example())["id"]

        @contextmanager
        def daemon():
            worker = subprocess.Popen(cmd + run, stdin=subprocess.DEVNULL, start_new_session=True)
            try:
                yield
                assert worker.poll() is None
            finally:
                if worker.poll() is None:
                    worker.kill()
                worker.wait(timeout=4)

        def wait(status, reason=None):
            until = time.monotonic() + 10
            while time.monotonic() < until:
                reply = client("status", key)
                if reply["status"] == status and (reason is None or reply["reason"] == reason):
                    return reply
                time.sleep(0.05)
            raise AssertionError("Worker status timeout")

        try:
            with daemon():
                key = submit()
                assert wait("queued", "busy")["attempts"] == 0 and not fake.history
                result["busy_calls"] = len(fake.history)
                client(*run, "--once", fail=True)
                fake.busy = False
                first = wait("waiting_approval")
                assert client("diff", key)["digest"] == first["digest"]
                assert flag.read_text() == "off\n"
            with daemon():
                assert client("status", key)["digest"] == first["digest"]
                client("approve", key, "mismatch", fail=True)
                client("approve", key, first["digest"])
                second = wait("waiting_approval")
                assert second["done"] == ["flag"] and second["attempts"] == 2
                assert label.read_text() == "old\n"
                assert fake.history[1]["files"] == {"flags.txt": "active\n", "label.txt": "old\n"}
                assert all(set(task) == {"goal", "rules", "step", "verified_dependencies", "target", "files"}
                           for task in fake.history)
                client("approve", key, first["digest"], fail=True)
                client("approve", key, second["digest"])
                status = wait("complete")
                assert len(status["usage"]) == len(fake.history) == 2
                assert (root / "unlisted.txt").read_text() == "untouched"
                result["approved_after_restart"] = len(status["done"])
                result["calls_for_two_edits"] = len(fake.history)
                fake.slow = True
                fake.entered.clear()
                key = submit("--allow-edits")
                assert fake.entered.wait(5)
                client("pause", key)
                wait("paused")
                assert flag.read_text() == "off\n"
                fake.slow = False
                client("resume", key)
                assert wait("complete")["attempts"] == 3
                result["resumed_after_pause"] = True
                fake.slow = True
                fake.entered.clear()
                key = submit("--allow-edits")
                assert fake.entered.wait(5)
                client("cancel", key)
                assert wait("cancelled")["attempts"] == 1
            client(*run, "--drain")
            assert flag.read_text() == "off\n" and label.read_text() == "old\n"
            result["writes_on_cancel"] = 0
        finally:
            fake.release.set()
            fake.shutdown()
    return result


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
