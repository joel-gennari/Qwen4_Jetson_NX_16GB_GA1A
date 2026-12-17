"""Profile a bounded window of the Round 96 stock task. Never export answers."""
from http.client import IncompleteRead
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.request import Request, urlopen

import trial

DELAY = 42
DURATION = 2


class Server:
    """Resolve the single isolated server instead of using the profiler PID."""
    def __init__(self, profiler):
        self.poll = profiler.poll

    @property
    def pid(self):
        return int(subprocess.check_output(["pgrep", "-x", "llama-server"]))


def stream(task, started):
    body = dict(model="qwen4", messages=[dict(role="user", content=task[1])],
                stream=True, cache_prompt=False, max_tokens=task[2], temperature=0, seed=1)
    req = Request("http://127.0.0.1:18094/v1/chat/completions", json.dumps(body).encode(),
                  {"Content-Type": "application/json"})
    first = last = None
    chunks = 0
    shutdown_event = False
    try:
        with urlopen(req, timeout=30) as reply:
            for line in reply:
                if not line.startswith(b"data: "):
                    continue
                if line.strip() == b"data: [DONE]":
                    raise ValueError("Generation ended before the profiler interrupted it")
                event = json.loads(line[6:])
                if "error" in event:
                    # The server may report a cancellation event first on SIGTERM.
                    shutdown_event = True
                    break
                if any(c.get("delta", {}).get("content") for c in event.get("choices", [])):
                    last = time.monotonic() - started
                    if first is None:
                        first = last
                    chunks += 1
    except (IncompleteRead, ConnectionResetError):
        pass  # Nsight terminates the server at the end of the trace.
    if not chunks or first >= DELAY - 1 or last < DELAY + DURATION - 0.5:
        raise RuntimeError(f"Insufficient decode overlap: {first}, {last}, {chunks}")
    return dict(first_s=round(first, 3), last_s=round(last, 3), chunks=chunks, shutdown_event=shutdown_event)


def capture(out, index, mode, draft, context, batch, depth, block):
    task = json.loads((trial.HERE/"tasks.json").read_text())["blocks"][block][0]
    if task[0] != "stock":
        raise ValueError("Unexpected task")
    cmd, env, paths = trial.launch(mode, context, batch, depth, draft)
    log = out/f"{index}.log"
    profile = ["nsys", "profile", "--sample=none", "--cpuctxsw=none", "--trace=cuda",
               "--cuda-graph-trace=node", f"--delay={DELAY}", f"--duration={DURATION}",
               "--kill=sigterm", "--export=sqlite", f"--output={out}/{index}",
               "/usr/bin/env", "LD_LIBRARY_PATH="+env["LD_LIBRARY_PATH"],
               "GGML_CUDA_GRAPH_CHUNK_SIZE="+env["GGML_CUDA_GRAPH_CHUNK_SIZE"]]
    started = time.monotonic()
    with log.open("xb") as f:
        proc = subprocess.Popen(profile+cmd, cwd=trial.ROOT, stdout=f, stderr=subprocess.STDOUT)
    try:
        trial.ready(Server(proc), paths, context)
        trial.measure(log, trial.SMOKE, "smoke", False, index)
        offset = log.stat().st_size
        time.sleep(max(0, started+DELAY-7-time.monotonic()))
        generation = stream(task, started)
        rc = proc.wait(60)
        if rc not in (0, 143, -15) or not (out/f"{index}.sqlite").stat().st_size:
            raise RuntimeError(f"Profile failed: {rc}")
        content = log.read_bytes()
        if generation["shutdown_event"] or rc:
            if b"cancel task" not in content[offset:] or generation["last_s"] < DELAY+DURATION-0.5:
                raise RuntimeError("No matching cancellation at trace end")
        if re.findall(rb"qwen4_route=(\w+)", content[offset:]) != [b"coding"]:
            raise RuntimeError("Unexpected route")
        dispatch = sorted(set(re.findall(r"GA1A_DOWN72 (\w+ mode=\d+)", content.decode(errors="replace"))))
        if len(dispatch) != 3:
            raise RuntimeError("Unexpected down72 dispatch")
        record = dict(mode=mode, context=context, batch=batch, depth=depth, draft=draft,
                      task=task[0], prompt_sha256=trial.sha256(task[1].encode()).hexdigest(),
                      route="coding", delay=DELAY, duration=DURATION, generation=generation,
                      profile_exit=rc, dispatch=dispatch, loaded=[str(p.relative_to(trial.ROOT)) for p in paths])
        (out/f"{index}.json").write_text(json.dumps(record, indent=2)+"\n")
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(30)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise


if __name__ == "__main__":
    sys.path.insert(0, str(trial.ROOT))
    capture(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4], *map(int, sys.argv[5:]))
