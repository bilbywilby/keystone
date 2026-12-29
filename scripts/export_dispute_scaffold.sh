#!/usr/bin/env bash
set -euo pipefail
umask 077
export LC_ALL=C
export PYTHONDONTWRITEBYTECODE=1

TARGET_DIR="${1:-${PWD}/keystone_dispute_scaffold}"
TMP_ROOT="${TMPDIR:-/tmp}"
mkdir -p "$TMP_ROOT" "$TARGET_DIR"
chmod 0700 "$TARGET_DIR"

for f in keystone_dispute/__init__.py keystone_dispute/ledger.py keystone_dispute/__main__.py docs/DISPUTE_LEDGER_CLI.md; do
  mkdir -p "$TARGET_DIR/$(dirname "$f")"
  cp -f -- "$f" "$TARGET_DIR/$f"
  chmod 0600 "$TARGET_DIR/$f"
done

python3 - "$TARGET_DIR" <<'PY'
import hashlib
from pathlib import Path
import sys
root = Path(sys.argv[1])
entries = []
for p in sorted(root.rglob('*')):
    if p.is_file() and p.name != 'MANIFEST.sha256':
        entries.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}")
(root/'MANIFEST.sha256').write_text('\n'.join(entries) + '\n', encoding='utf-8')
os = __import__('os'); os.chmod(root/'MANIFEST.sha256', 0o600)
print(f'OK exported {root}')
PY
