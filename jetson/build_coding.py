"""Isolated local builds for round 2. Keep the pinned tree and the mixed library intact."""
import os
import sys
import shlex
import subprocess as sp
from pathlib import Path

root = Path(__file__).resolve().parent
repo = root / "llama.cpp"
os.chdir(repo / "build")
revision = sp.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
if revision != "1f48d0c2dfbd2677bfd728649b71ef49e93afa80":
    raise RuntimeError("Recheck source anchors for this revision")
sp.run(["git","diff","--exit-code","HEAD","--","../src"],check=True)
selected = set(sys.argv[1:]) or {"sparse", "shortlist"}
if not selected <= {"sparse", "shortlist", "fast"}:
    raise ValueError("Unknown coding build")
work = root / "coding-build"
work.mkdir(exist_ok=True)
commands = sp.check_output(["ninja", "-t", "commands", "llama"], text=True).splitlines()
link_line, = [s for s in commands if " -shared " in s and " -o bin/libllama.so." in s]
units = list(Path("src/CMakeFiles/llama.dir/Unity").glob("*.cxx"))

def unit_for(source):
    found = [p for p in units if str(source) in p.read_text()]
    if not found:
        return source
    unit, = found
    return unit

def build(name, changes):
    if name not in selected:
        return
    dest = work / name
    dest.mkdir(exist_ok=True)
    link = shlex.split(link_line.removeprefix(": && ").removesuffix(" && :"))
    link[link.index("-o")+1] = str(dest / "libllama.so.1")
    def replace(unit, obj):
        if unit.is_absolute():
            old = "src/CMakeFiles/llama.dir/" + unit.name + ".o"
        else:
            old = str(unit) + ".o"
        link[link.index(old)] = str(obj)
    mixed = unit_for(repo/"src/models/qwen4exp.cpp")
    substitutions = {}
    for source, code in changes.items():
        unit = unit_for(source)
        target = dest/source.name
        target.write_text(code)
        substitutions.setdefault(unit, {})[source] = target
    if mixed not in substitutions:
        replace(mixed, root/"mixed/mixed.o")
    for unit, files in substitutions.items():
        if unit.is_absolute():
            modified = files[unit]
        else:
            text = unit.read_text()
            for src, replacement in files.items():
                text = text.replace(str(src), str(replacement))
            modified = dest/unit.name
            modified.write_text(text)
        cmd, = [s for s in commands if s.endswith(" -c " + str(unit.resolve()))]
        flags = shlex.split(cmd)
        obj = dest/(unit.name+".o")
        sp.run(flags[:flags.index("-MD")] + ["-I"+str(repo/"src/models"), "-o",str(obj),"-c",str(modified)], check=True)
        replace(unit, obj)
    sp.run(link, check=True)
    sp.run(["sha256sum", str(dest/"libllama.so.1")],check=True)

sampler = repo / "src/llama-sampler.cpp"
text = sampler.read_text()
pos = text.index("    // Apply frequency and presence penalties to the cur_p", text.index("static void llama_sampler_penalties_apply("))
# Keep the original implementation for truncated, duplicated or permuted IDs.
fast = """
    if (cur_p->size == (size_t) ctx->n_vocab) {
        bool dense = true;
        for (size_t i = 0; i < cur_p->size; ++i) {
            if (cur_p->data[i].id != (llama_token) i) { dense = false; break; }
        }
        if (dense) {
            for (const auto & entry : ctx->token_count) {
                const auto id = entry.first;
                if (id < 0 || (size_t) id >= cur_p->size) { continue; }
                float & logit = cur_p->data[id].logit;
                if (logit <= 0) { logit *= ctx->penalty_repeat; }
                else { logit /= ctx->penalty_repeat; }
                logit -= float(entry.second) * ctx->penalty_freq + float(entry.second > 0) * ctx->penalty_present;
            }
            cur_p->sorted = false;
            return;
        }
    }

"""
changes = {sampler: text[:pos] + fast + text[pos:]}
build("sparse", changes)
# Only the auxiliary selector sees a shortlist. The target distribution stays full.
dft = repo / "src/models/dflash.cpp"
sel = repo / "src/models/dflash2.cpp"
anchor = "    cur = build_lora_mm(output, cur);"
pos = dft.read_text().index(anchor, dft.read_text().index("graph_base::build_logits("))
head = """
    if (model.dflash_selector_hidden && !model.d2t && output->ne[1] > 65536) {
        output = ggml_view_2d(ctx0, output, output->ne[0], 65536, output->nb[1], 0);
    }
"""
changes[dft] = dft.read_text()[:pos] + head + dft.read_text()[pos:]
call = "    build_dflash2_selector(*this, model, inp_tokens);"
assert sel.read_text().count(call) == 1
changes[sel] = sel.read_text().replace(call,call+"""
    // This model only hands the packed selector lattice to the verifier.
    // Never expose a short buffer to a caller expecting n_vocab logits.
    if (res->t_logits->ne[0] < (int64_t) model.vocab.n_tokens()) {
        res->t_logits = nullptr;
    }
""")
build("shortlist", changes)

# Historical failed experiment only. The first trial raised a CUDA memory
# error. Excluded from default builds and unavailable in the chat launcher.
# With every block selected, use the standard causal mask. Keep every cache
# write so a sequence can grow past the cutoff without losing its history.
qwen = repo / "src/models/qwen4exp.cpp"
baseline = (root/"mixed/qwen4exp.cpp").read_text()
anchor = "    ggml_tensor * pooled = kpool_cache.gather_pooled(inp_kpool->pool_cells);"
assert baseline.count(anchor) == 1
changes[qwen] = baseline.replace(anchor, """
    if (n_pool <= hparams.indexer_top_k / kpool && inp_kpool->n_kv <= hparams.indexer_top_k) {
        return nullptr;
    }
""" + anchor)
build("fast", changes)
