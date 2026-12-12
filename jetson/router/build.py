"""Build one private server shared library, leaving upstream sources and binaries alone."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
repo = here.parent/"llama.cpp"
pin = "1f48d0c2dfbd2677bfd728649b71ef49e93afa80"

def actions():
    sections = {"Edit actions": [], "New work and questions": []}
    current = None
    for line in (here / "ROUTING.md").read_text().splitlines():
        if line.startswith("## "):
            current = sections[line[3:]]
        elif line.startswith("- "):
            if current is None or not re.fullmatch("[a-z]+( [a-z]+)*", line[2:]):
                raise ValueError(line)
            current.append(" "+line[2:]+" ")
    edit, new = sections.values()
    if not edit or not new or set(edit) & set(new):
        raise ValueError("Missing or conflicting actions")
    return "".join('static constexpr const char * '+name+'[] = {' +
                   ','.join(map(json.dumps, keys))+'};\n'
                   for name, keys in [('edit_actions',edit), ('new_actions',new)])

def patch(text):
    def once(source, before, after):
        if source.count(before) != 1:
            raise ValueError("Source anchor changed "+before)
        return source.replace(before,after)
    text = once(text,'#include "server-chat.h"', '#include "server-chat.h"\n#include "route.hpp"')
    anchor = "            task.apply_chat_session(chat_session);"
    # The server still has both drafters. Only this task's history for
    # speculative matching changes. Real attention and KV state stay intact.
    text = once(text, anchor, """
            auto & types = task.params.speculative.types;
            if (!qwen4_route::request_edit(data)) {
                types.erase(std::remove(types.begin(), types.end(), COMMON_SPECULATIVE_TYPE_NGRAM_SIMPLE), types.end());
            }
            SRV_INF("qwen4_route=%s task=%d\\n",
                std::find(types.begin(), types.end(), COMMON_SPECULATIVE_TYPE_NGRAM_SIMPLE) != types.end()
                    ? "edits" : "coding", task.id);
""" + anchor)
    return once(text, "                        slot.spec_prompt = slot.prompt.tokens.get_text_tokens();", """
                        const auto & types = slot.task->params.speculative.types;
                        if (std::find(types.begin(), types.end(), COMMON_SPECULATIVE_TYPE_NGRAM_SIMPLE) != types.end()) {
                            slot.spec_prompt = slot.prompt.tokens.get_text_tokens();
                        } else {
                            slot.spec_prompt.clear();
                        }""")

def run(args):
    return sp.check_output(args,text=True).strip()

def main(target):
    if not re.fullmatch("r[0-9]+", target):
        raise ValueError("Use a fresh revision such as r1")
    os.chdir(repo / "build")
    if run(["git","rev-parse","HEAD"]) != pin:
        raise RuntimeError("Recheck pinned implementation")
    sp.run(["git","diff","--exit-code","HEAD","--","../tools/server","../common"],check=True)
    dest = here / target
    dest.mkdir()
    (dest/"actions.hpp").write_text(actions())
    src = repo/"tools/server/server-context.cpp"
    changed = dest/src.name
    changed.write_text(patch(src.read_text()))
    commands = run(["ninja","-t","commands","llama-server"]).splitlines()
    compile_line, = [s for s in commands if s.endswith(" -c "+str(src))]
    link_line, = [s for s in commands if " -o bin/libllama-server-impl.so " in s]
    obj = dest/"server-context.cpp.o"
    flags = shlex.split(compile_line)
    sp.run(flags[:flags.index("-MD")] + ["-I"+str(here),"-I"+str(dest),"-o",str(obj),"-c",str(changed)],check=True)
    # The private object resolves these symbols before the linker examines the archive.
    link = shlex.split(link_line.removeprefix(": && ").removesuffix(" && :"))
    lib = dest/"libllama-server-impl.so"
    link[link.index("-o")+1] = str(lib)
    link.insert(link.index("tools/server/libserver-context.a"),str(obj))
    sp.run(link,check=True)
    print(pin)
    for f in [here/"build.py",here/"route.hpp",here/"ROUTING.md",changed,lib]:
        print(hashlib.sha256(f.read_bytes()).hexdigest(), f.name)

if __name__ == "__main__":
    main(sys.argv[1])
