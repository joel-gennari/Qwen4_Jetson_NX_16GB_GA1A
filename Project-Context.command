#!/bin/bash
# Mac-only review tool. No upload, inference request, clipboard change or source modification.
set -euo pipefail
umask 077
cd "$(dirname "$0")/project_context"
echo "Choose a Git project. This tool selects local files for you to review."
root=${1:-$(osascript -e 'POSIX path of (choose folder with prompt "Choose a project for Qwen4" default location (path to desktop folder))')}
root=$(git -C "$root" rev-parse --show-toplevel)
echo "Project $root"
read -r -p 'Filename keywords or class name > ' focus
[[ -n "$focus" ]] || exit 0
read -r -p 'Question to put after the source (optional) > ' question
read -r -p 'Source budget in KiB (default 48) > ' kib
kib=${kib:-48}
[[ $kib =~ ^[1-9][0-9]?$ ]] || { echo "Choose 1–99 KiB."; exit 2; }
options=("$root" --focus "$focus" --budget "$((kib*1024))" --limit 5)
python3 -B scope.py "${options[@]}"
echo "Review the selection. Private files may include secrets or customer data."
read -r -p 'Create a private local text file and open it for review? [y/N] ' answer
[[ "$answer" == y || "$answer" == Y ]] || exit 0
folder=$(mktemp -d "$HOME/Qwen4-review.XXXXXXXX")
file="$folder/source.txt"
python3 -B scope.py "${options[@]}" --bundle "$file" --question "$question"
if [[ -r vocab.json ]] && command -v node >/dev/null; then
    node count.mjs "$file" || echo 'Token estimate unavailable.'
    echo "Aim for at most 28,672 tokens in a fresh 32K chat. Reduce the budget if needed."
fi
echo "Review $file before pasting. Delete this private copy when finished."
open -t "$file"
