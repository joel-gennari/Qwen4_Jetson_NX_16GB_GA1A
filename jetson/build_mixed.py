"""Build a separate Qwen4 DFlash experiment against our pinned llama.cpp Ninja build."""
from pathlib import Path
import shlex
import subprocess
import os

root = Path(__file__).resolve().parent
repo = root / "llama.cpp"
os.chdir(repo / "build")
if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != "1f48d0c2dfbd2677bfd728649b71ef49e93afa80":
    raise RuntimeError("Recheck patch for this revision")
out = root / "mixed"
out.mkdir(exist_ok=True)
source = repo / "src/models/qwen4exp.cpp"
new_source = out / source.name
text = source.read_text()
idx = text.index("        if ((size_t) il < cparams.embeddings_layer_inp.size()")
end = text.index("        if (hparams.is_ple(il))", idx)
tap = text[idx:end]
assert tap.count("hc_stream_mean(ctx0, res_hc)") == 1 and tap.count("if (") == 1
text = text[:idx] + text[end:]
pos = text.index("        ggml_build_forward_expand(gf, cur);", idx)
# Only change what goes to the drafter. The attention path keeps its original input.
text = text[:pos] + tap.replace("hc_stream_mean(ctx0, res_hc)", "attn_mix.cur") + text[pos:]
new_source.write_text(text)
directory = Path("src/CMakeFiles/llama.dir/Unity")
unit, = [p for p in directory.glob("*.cxx") if str(source) in p.read_text()]
modified = out / unit.name
modified.write_text(unit.read_text().replace(str(source), str(new_source)))
commands = subprocess.check_output(["ninja", "-t", "commands", "llama"], text=True).splitlines()
compile_line, = [line for line in commands if line.endswith(" -c " + str(unit.resolve()))]
link_line, = [line for line in commands if " -shared " in line and " -o bin/libllama.so." in line]
obj = str(out / "mixed.o")
flags = shlex.split(compile_line)
args = flags[:flags.index("-MD")] + ["-I" + str(source.parent), "-o", obj, "-c", str(modified)]
link = shlex.split(link_line.removeprefix(": && ").removesuffix(" && :"))
link[link.index("-o") + 1] = str(out / "libllama.so.1")
link[link.index(str(unit) + ".o")] = obj
subprocess.run(args, check=True)
subprocess.run(link, check=True)
