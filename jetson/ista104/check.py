"""Verify the hook against pinned, private source and launch manifests offline."""
from hashlib import sha256
import json
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

from jetson.ista99.link import checked, commands
from jetson.ista101 import link as gate
from jetson.ista104 import bundle, link


def check(private):
    receipt = checked(private/"qualification.txt", gate.RECEIPT)
    old = checked(private/"mmvq.cu", next(row.split()[0] for row in receipt.splitlines() if row.endswith("  mmvq.cu")))
    raw = checked(private/"commands.txt", gate.COMMANDS)
    base, = [Path(s[2:]) for s in shlex.split(raw.splitlines()[0]) if s.startswith("-I") and s.endswith("/ista99/full")]
    commands(raw, base, base.parent.parent/"trial104/full")
    with TemporaryDirectory() as tmp:
        out = Path(tmp)/"trial104"
        bundle.build(out, "ista99", gate.RECEIPT, gate.COMMANDS, {})
        subprocess.run(["bash", "-n", out/"run"], check=True)
        observed = link.dispatch(old)
        unhooked = observed.replace((out/"counter.inc").read_text(), "").replace(
            "#include <mutex>\n#include <array>\n", "")
        if unhooked != old:
            raise ValueError("Modified unrelated CUDA code")
        one = gate.dispatch(old)
        link.launch_geometry(one, {"IQ2_XS": 5})
        if link.dispatch(one).count("gate100<") != 1:
            raise ValueError("Changed gate")
        return dict(counter_sha256=sha256((out/"counter.inc").read_bytes()).hexdigest(),
                    round99_inputs_sha256=sha256((out/"inputs.sha256").read_bytes()).hexdigest(),
                    round99_observed_source_sha256=sha256(observed.encode()).hexdigest())


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
