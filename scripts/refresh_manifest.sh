#!/bin/sh
set -eu
umask 077

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

# Refresh MANIFEST.sha256 for gate-required and key tracked artifacts.
python3 - << 'PY'
import hashlib
from pathlib import Path
root = Path('.')
targets = [
    "Health/fixtures/fixtures_manifest.json",
    "Health/src/fixtures_manifest_tool.py",
    "Health/src/validation_summary.py",
    "Health/tests/test_fixtures_manifest.py",
    "Health/tests/test_validation_summary.py",
    "Health/tests/test_resources_integrity.py",
    ".github/workflows/fixtures_manifest_gate.yml",
    "scripts/verify_manifest_gate.sh",
    "scripts/hooks/pre-commit",
    "scripts/refresh_manifest.sh",
    "scripts/verify_wiki.sh",
    "scripts/run_manifest_negative_tests.sh",
    "scripts/check_action_pins.sh",
    "scripts/verify_mpfs_gpci_ncci_pack_diff.py",
    "Health/tests/test_mpfs_gpci_ncci_pack_diff.py",
]
existing = {}
manifest_file = root / 'MANIFEST.sha256'
if manifest_file.exists():
    for line in manifest_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        digest, rel = line.split('  ', 1)
        existing[rel] = digest
for rel in targets:
    existing[rel] = hashlib.sha256((root / rel).read_bytes()).hexdigest()
lines = [f"{existing[rel]}  {rel}" for rel in sorted(existing)]
manifest_file.write_text('\n'.join(lines) + '\n', encoding='utf-8')
print(f'updated {len(lines)} entries')
PY

sh scripts/verify_manifest_gate.sh >/dev/null
python3 -m unittest test_manifest_and_leak_guard -v
