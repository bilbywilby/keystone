#!/bin/sh
set -eu
umask 077

# Purpose: Create an offline git bundle + SHA-256 sidecar for rollback/checkpoint.
# Use case: Before risky bulk changes, capture a verified local bundle.
# Example: sh scripts/make_release_checkpoint.sh .tmp_checkpoints/keystone-prechange.bundle

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

OUT="${1:-.tmp_checkpoints/keystone-$(date -u +%Y%m%dT%H%M%SZ).bundle}"
mkdir -p "$(dirname "$OUT")"

if [ -e "$OUT" ] || [ -e "$OUT.sha256" ]; then
  echo "refusing to overwrite existing output/sidecar" >&2
  exit 2
fi

git bundle create "$OUT" --all >/dev/null
python3 - <<'PY' "$OUT"
import hashlib, sys
from pathlib import Path
p=Path(sys.argv[1])
b=p.read_bytes()
Path(str(p)+'.sha256').write_text(hashlib.sha256(b).hexdigest()+'  '+p.name+'\n')
print('bundle='+str(p))
print('sha256='+hashlib.sha256(b).hexdigest())
print('bytes='+str(len(b)))
PY
