"""Detached reference-only window. Run from a fresh private lab outside ~/qwen4."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HOME = Path.home()
BASE = HOME / ".local/share/ga1a-ista/current"
LAB = Path.cwd()
PIN = "c857b90d1d21b7c3b22c111c33bcf9e3d5ec433eb5f477ae8e01c3aa706c7c57"


def main(action):
    if (LAB.parent != HOME or not LAB.name.startswith("horizonkv.") or LAB.stat().st_mode & 0o077
            or BASE.resolve().name != "r144"
            or hashlib.sha256((BASE/"ga1a_os/ista_resident.py").read_bytes()).hexdigest() != PIN):
        raise SystemExit("unexpected lab or owner")
    sys.path.insert(0, str(HOME/".local/share/ga1a-os/current"))
    import ga1a_os
    ga1a_os.__path__.insert(0, str(BASE/"ga1a_os"))
    from ga1a_os import ista_resident as r
    r.h.check_board()
    r.s.verify_files(r.engine)
    root = r.s.ROOT
    monitor = LAB/"jetson/tune/monitor.py"
    if hashlib.sha256(monitor.read_bytes()).hexdigest() != r.s.PINS[r.s.MONITOR]:
        raise SystemExit("guard mismatch")
    subprocess.run(["sha256sum", "--quiet", "-c", LAB/"jetson/boost72.sha256"], cwd=root, check=True)
    commands = {"build": ["bash", "horizonkv/build.sh"],
                "smoke": ["python3", "-IB", "horizonkv/check.py", "src", "build", "--cuda"],
                "long": ["python3", "-IB", "horizonkv/check.py", "src", "build", "--cuda", "--long"],
                "models": ["python3", "-IB", "horizonkv/models.py"]}
    commands["stress"] = commands["models"] + ["--stress"]
    for model in ("qwen4", "ista"):
        for mode in ("hybrid", "resident"):
            commands[model+"-"+mode] = ["python3", "-IB", "horizonkv/longrun.py", model, mode]
    sequence = ("smoke", "long", "models") if action == "screen" else (action,)
    if action == "graphs":
        sequence = ("build", "smoke", "long")
    if action == "qualify":
        sequence = ("build", "smoke", "long", "models")
    if not all(step in commands for step in sequence):
        raise ValueError("unknown experiment")
    job = Path(tempfile.mkdtemp(prefix=action+"-", dir=LAB))
    print("job", job.name, flush=True)
    env = dict(HOME=str(HOME), PATH="/usr/local/cuda/bin:/usr/bin:/bin", LANG="C.UTF-8",
               TMPDIR=str(job), LD_LIBRARY_PATH=str(LAB/"build/bin")+":/usr/local/cuda/lib64",
               GGML_CUDA_GRAPH_CHUNK_SIZE="512")
    run_idle(r, job, env, monitor, commands, sequence)
    print("passed", action, flush=True)


def run_idle(r, job, env, monitor, commands, sequence):
    """Never stop a busy owner. Release the experiment lock before restoration."""
    with r.lock(r.h.STATE/r.SWITCH):
        r.attach()
        r.stop_idle()
        try:
            with r.lock(r.s.ROOT/"runs/lock"):
                r.environment_clear()
                for step in sequence:
                    folder = job / step
                    folder.mkdir()
                    env["TMPDIR"] = str(folder)
                    print("running", step, flush=True)
                    subprocess.run(["python3", "-IB", monitor, folder/"guard.csv", "timeout", "-k", "10",
                                    "5400" if "-" in step else "1800", *commands[step]], env=env, check=True)
        finally:
            r.start()
            r.main("status")


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1])
