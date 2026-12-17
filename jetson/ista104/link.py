"""Clone a qualified private build and add a host-only shape observer."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GATES = {"IQ2_XS": "gate100", "IQ3_S": "gate102"}


def config(control, receipt, commands, gates):
    if not re.fullmatch(r"ista[0-9]+[a-z0-9_]*", control):
        raise ValueError("Invalid control directory")
    if not all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in (receipt, commands)):
        raise ValueError("Expected two SHA-256 digests")
    if not set(gates) <= GATES.keys() or any(type(m) is not int or not 1 <= m <= 11 for m in gates.values()):
        raise ValueError("Unexpected gate configuration")
    return dict(control=control, receipt=receipt, commands=commands, gates=gates)


def dispatch(source):
    case = "            constexpr int c_ncols_dst = 5;\n"
    call = "            mul_mat_vec_q_switch_fusion<type, c_ncols_dst>("
    if source.count(case) != 1 or source.count("#include <cstdio>") != 1 or "ISTA_DENSE104" in source:
        raise ValueError("Unexpected host source")
    start = source.index(case)+len(case)
    pos = source.index(call, start)
    if source[start:pos].count("\n") != 1 or "dims = calc_launch_params<type>" not in source[start:pos]:
        raise ValueError("Unexpected launch site")
    code = source[:pos]+(HERE/"counter.inc").read_text()+source[pos:]
    return code.replace("#include <cstdio>", "#include <cstdio>\n#include <mutex>\n#include <array>")


def headers(gates):
    return ["packed.cuh", "tile.cuh", "iq3.cuh"]+[GATES[k]+".cuh" for k in sorted(gates)]


def launch_geometry(source, gates):
    """Derive the actual variant and dimensions from the pinned host launch."""
    launches = {}
    for kind, name in GATES.items():
        if kind not in gates:
            if name+"<" in source:
                raise ValueError("Omitted gate")
            continue
        match = re.findall(name+r"<([0-9, ]+)><<<dim3\((\d+),\s*40\),\s*dim3\(32,\s*(\d+)\)", source)
        if len(match) != 1 or f"ISTA_GATE {kind} mode={gates[kind]}\\n" not in source:
            raise ValueError("Gate launch or marker mismatch")
        spec, gx, by = match[0]
        values = list(map(int, spec.split(",")))
        if len(values) != 6 or int(by) != values[0] or int(gx)*int(by)*values[-1] != 256:
            raise ValueError("Invalid row tile")
        launches[name] = dict(spec=values, dims=[int(gx), 40, 1, 32, int(by), 1])
    return launches


def link():
    from original import checked, commands
    pins = config(**json.loads((HERE/"control.json").read_text()))
    base = ROOT/pins["control"]/"full"
    out = HERE/"full"
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT/"llama.cpp", text=True).strip() != (
            "1f48d0c2dfbd2677bfd728649b71ef49e93afa80"):
        raise ValueError("Requalify upstream")
    files = headers(pins["gates"])
    receipt = checked(base/"qualification.txt", pins["receipt"])
    names = [line.split()[1] for line in receipt.splitlines()]
    expected = files+["mmvq.cu", "mmvq.o", "candidate.so"]
    if sorted(names) != sorted(expected):
        raise ValueError("Unexpected control file set")
    subprocess.run(["sha256sum", "--quiet", "-c", "qualification.txt"], cwd=base, check=True)
    cmds = commands(checked(base/"commands.txt", pins["commands"]), base, out)
    source = (base/"mmvq.cu").read_text()
    geometry = launch_geometry(source, pins["gates"])
    out.mkdir()
    for name in files:
        shutil.copyfile(base/name, out/name)
    (out/"mmvq.cu").write_text(dispatch(source))
    (out/"commands.txt").write_text("".join(shlex.join(cmd)+"\n" for cmd in cmds))
    for cmd in cmds:
        subprocess.run(cmd, cwd=out, env=dict(os.environ, TMPDIR=str(out), CUDA_CACHE_PATH=str(out/"cache")), check=True)
    digest = subprocess.check_output(["sha256sum", *expected], cwd=out, text=True)
    (out/"qualification.txt").write_text(digest)
    (out/"geometry.json").write_text(json.dumps(geometry, indent=2)+"\n")
    (out/"libggml-cuda.so.1").symlink_to("candidate.so")


if __name__ == "__main__":
    link()
