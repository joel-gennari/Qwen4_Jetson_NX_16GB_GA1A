#!/bin/bash
# Read only the model's BPE strings from the Jetson. Local file inputs never travel.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
cache="$HOME/.local/share/qwen4"
mkdir -p "$cache"
temp=$(mktemp "$cache/.vocab.XXXXXXXX")
trap 'rm -f "$temp"' EXIT
{
    sed '/^def inspect(/,$d' ../portability/inventory.py
    cat <<'PY'
path=Path('models/Qwen4-35B-A3B-UD-IQ1_M-00001-of-00002.gguf')
out={}
with path.open('rb') as f:
    r=Header(f)
    assert r.take(4)==b'GGUF' and r.num()==3
    nt,keys=r.num('Q'),r.num('Q')
    for _ in range(keys):
        k,kind=r.string().decode(),r.num()
        if k in ('tokenizer.ggml.tokens','tokenizer.ggml.merges'):
            assert kind==ARRAY and r.num()==STRING
            n=r.num('Q')
            assert 0<n<2000000
            out[k.split('.')[-1]]=[r.string().decode() for _ in range(n)]
        elif k=='tokenizer.ggml.pre':
            out['pre']=r.value(kind).decode()
        else:
            r.value(kind)
assert out['pre']=='qwen4' and len(out['tokens'])==248320 and out['merges']
print(json.dumps(out,ensure_ascii=False))
PY
} | ssh jetson 'cd ~/qwen4 && python3 -' >"$temp"
mv "$temp" "$cache/vocab.json"
