#!/bin/sh
set -eu
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT/app"
PORT="${1:-8080}"
echo "Starting Keystone Health easy app..."
echo "Open this in your browser: http://localhost:${PORT}"
echo "Press Ctrl+C to stop."
python3 -m http.server "$PORT"
