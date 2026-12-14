#!/bin/sh
# Run from the repository root with the published baseline commit available.
set -eu
case "${1:-}" in
    dev|confirmation) ;;
    *) echo 'Choose dev or confirmation' >&2; exit 1 ;;
esac
scratch=$(mktemp -d)
trap 'unlink "$scratch/specialists.py"; rmdir "$scratch"' EXIT
git show 15f985fb232aae7c134b5d46fdec54ce6fcef153:chat/specialists.py > "$scratch/specialists.py"
echo '{"before":'
PYTHONPATH="$scratch" python3 -B quality/routes48/score.py "$1"
echo ',"after":'
PYTHONPATH=chat python3 -B quality/routes48/score.py "$1"
echo '}'
