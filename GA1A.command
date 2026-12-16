#!/bin/sh
# Open the owner's terminal client over the existing, verified SSH connection.
exec ssh -t -o StrictHostKeyChecking=yes jetson 'exec "$HOME/.local/bin/ga1a"'
