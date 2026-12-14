#!/bin/sh
# Run only from the reviewed source tree. Enrollment is separate.
set -eu
umask 077
base="$HOME/.local/share/qwen4/replay"
bin="$HOME/.local/bin/qwen-replay"
mkdir -p "$base" "$HOME/.local/bin"
test ! -L "$base"
test ! -L "$bin"
if [ -e "$bin" ] && ! grep -q '^# Qwen replay launcher$' "$bin"; then
    echo "Existing command left untouched" >&2
    exit 1
fi
if [ ! -x "$base/venv/bin/python3" ]; then
    python3 -m venv "$base/venv"
fi
"$base/venv/bin/python3" -I -m pip install --only-binary=:all: cryptography==51.0.1
install -m 600 "$(dirname "$0")/replay.py" "$base/replay.py"
install -m 600 "$(dirname "$0")/../audit.py" "$base/release_audit.py"
install -m 600 "$(dirname "$0")/guard.py" "$base/guard.py"
cat > "$bin" <<'EOF'
#!/bin/sh
# Qwen replay launcher
base="$HOME/.local/share/qwen4/replay"
case "${1:-}" in
    protect|guard-status|workspace|pre-push) script=guard.py ;;
    *) script=replay.py ;;
esac
exec "$base/venv/bin/python3" -I -B "$base/$script" "$@"
EOF
chmod 700 "$bin"
