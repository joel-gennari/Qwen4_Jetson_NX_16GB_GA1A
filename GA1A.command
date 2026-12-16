#!/bin/sh
# Open the owner's terminal client over the existing, verified SSH connection.
if [ "$#" -eq 1 ]; then
    if [ "$1" = ask ] && [ -t 0 ]; then
        echo "Pipe one question into ga1a ask." >&2
        exit 2
    fi
    case "$1" in
        ask|help|--help|about)
            exec ssh -T -o StrictHostKeyChecking=yes jetson 'exec "$HOME/.local/bin/ga1a"' "$1" ;;
    esac
fi
if [ "$#" -ne 0 ]; then
    echo "Use ga1a [ask|help|about]" >&2
    exit 2
fi
exec ssh -t -o StrictHostKeyChecking=yes jetson 'exec "$HOME/.local/bin/ga1a"'
