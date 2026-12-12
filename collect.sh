#!/bin/bash
# Run on the Mac from any directory. Copy finished trials from one Sydney day.
set -euo pipefail
cd "$(dirname "$0")"
day=${1:-$(date +%F)}
[[ "$day" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || exit 2
dir="results/$day"
mkdir -p "$dir/runs"
while IFS= read -r marker; do
    name=${marker%/exit}
    name=${name##*/}
    [[ "$name" =~ ^[0-9]{8}-[0-9]{6}-[A-Za-z0-9_-]+$ ]] || continue
    [[ ! -e "$dir/runs/$name/exit" ]] || continue
    staging=$(mktemp -d "$dir/staging.XXXXXX")
    rsync -a --exclude="*.log" --exclude="*.pid" "jetson:qwen4/runs/$name/" "$staging/"
    [[ -f "$staging/exit" && -f "$staging/command" ]]
    # Trim the terminal shell separator in Git. Leave original remote files intact.
    python3 -c 'from pathlib import Path; import sys; p=Path(sys.argv[1]); p.write_text(p.read_text().rstrip()+"\n")' "$staging/command"
    mv "$staging" "$dir/runs/$name"
done < <(ssh jetson "find qwen4/runs -mindepth 2 -maxdepth 2 -path '*/${day//-/}-*/exit' -type f" | sort)
python3 summarize.py "$dir/runs" >"$dir/summary.tsv"
cat "$dir/summary.tsv"
