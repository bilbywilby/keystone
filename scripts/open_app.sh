#!/bin/sh
set -eu
umask 077

# Purpose: Open the offline local browser app (no internet needed).
# Use case: Prefer clicking buttons over terminal.
# Example: sh scripts/open_app.sh
# Note: local-only server; bind is python http.server default (localhost loopback on modern usage).
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT/app"
PORT="${1:-8080}"
echo "Starting Keystone Health easy app..."
echo "Open this in your browser: http://localhost:${PORT}"
echo "Press Ctrl+C to stop."
python3 -m http.server "$PORT"
