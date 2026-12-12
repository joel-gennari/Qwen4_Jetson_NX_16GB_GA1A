"""Keep a small trailing checkpoint at long prompts independently of prefill batch size."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'router'))
import build

original=build.patch
def patch(text):
    text=original(text)
    anchor="static const int checkpoint_offsets[] = {4 + n_ubatch, 4};"
    if text.count(anchor)!=1: raise ValueError('Upstream checkpoint logic changed')
    # Only split long single-prefix prompts. Leave short benchmarks untouched.
    return text.replace(anchor,'''const int tail = slot.task->n_tokens() > 2048 ? 128 : n_ubatch;
                            const int checkpoint_offsets[] = {4 + tail, 4};''')
build.patch=patch
build.main(sys.argv[1])
