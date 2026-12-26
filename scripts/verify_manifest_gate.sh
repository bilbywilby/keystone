#!/bin/sh
set -eu

umask 077

# Purpose: Read-only manifest gate (format/sort/sha256 checks) for CI/local.
# Use case: Verify manifest integrity before commit/CI.
# Example: sh scripts/verify_manifest_gate.sh
REPO_ROOT="${REPO_ROOT:-.}"
MANIFEST_FILE="${REPO_ROOT}/MANIFEST.sha256"
TOOL_PATH="${REPO_ROOT}/Health/src/fixtures_manifest_tool.py"
TESTS_DIR="${REPO_ROOT}/Health/tests"

SCRATCH_DIR="$(mktemp -d "${TMPDIR:-/tmp}/manifest_gate.XXXXXX")"
cleanup() {
    rm -rf "${SCRATCH_DIR}"
}
trap cleanup EXIT INT TERM

SUMMARY_FILE="${SCRATCH_DIR}/fixtures_manifest_summary.txt"
RECEIPT_FILE="${SCRATCH_DIR}/fixtures_manifest_receipt.json"

PYTHONPATH="Health:Health/src" python3 "${TOOL_PATH}" verify \
    --summary-file "${SUMMARY_FILE}" \
    --json > "${RECEIPT_FILE}"

PYTHONPATH="Health:Health/src" python3 -m unittest discover \
    -s "${TESTS_DIR}" -p "test_fixtures_manifest.py" -v

PYTHONPATH="Health:Health/src" python3 -m unittest discover \
    -s "${TESTS_DIR}" -p "test_validation_summary.py" -v

PYTHONPATH="Health:Health/src" python3 -m unittest discover \
    -s "${TESTS_DIR}" -p "test_resources_integrity.py" -v

if [ ! -f "${MANIFEST_FILE}" ]; then
    printf 'missing MANIFEST.sha256 at %s\n' "${MANIFEST_FILE}" >&2
    exit 1
fi

FILTERED_MANIFEST="${SCRATCH_DIR}/manifest_subset.sha256"
grep -E '  (Health/fixtures/fixtures_manifest\.json|Health/src/fixtures_manifest_tool\.py|Health/src/validation_summary\.py|Health/tests/test_fixtures_manifest\.py|Health/tests/test_validation_summary\.py|Health/tests/test_resources_integrity\.py)$' \
    "${MANIFEST_FILE}" > "${FILTERED_MANIFEST}"

if [ ! -s "${FILTERED_MANIFEST}" ]; then
    printf 'no matching entries in %s for validation_summary gate\n' "${MANIFEST_FILE}" >&2
    exit 1
fi

if command -v sha256sum >/dev/null 2>&1; then
    (cd "${REPO_ROOT}" && sha256sum -c - < "${FILTERED_MANIFEST}")
else
    LC_ALL=C python3 - "${REPO_ROOT}" "${FILTERED_MANIFEST}" << 'PY'
import hashlib
import sys
from pathlib import Path

root = Path(sys.argv[1])
subset_path = Path(sys.argv[2])

failed = False
for line in subset_path.read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    expected, rel = line.split("  ", 1)
    target = root / rel
    if not target.is_file():
        sys.stderr.write(f"MISSING {rel}\n")
        failed = True
        continue
    actual = hashlib.sha256(target.read_bytes()).hexdigest()
    if actual != expected:
        sys.stderr.write(f"MISMATCH {rel}: expected={expected} actual={actual}\n")
        failed = True

sys.exit(1 if failed else 0)
PY
fi
