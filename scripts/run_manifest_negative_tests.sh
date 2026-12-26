#!/bin/sh
set -eu
umask 077

# Purpose: Run manifest-tool negative CLI tests (tamper/orphan/unsorted/missing).
# Use case: Prove fail-closed manifest behavior.
# Example: ./scripts/run_manifest_negative_tests.sh
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
REPO_ROOT="$(CDPATH= cd -- "${SCRIPT_DIR}/.." && pwd -P)"

TESTS="
Health/tests/test_fixtures_manifest_hardening.py
Health/tests/test_fixtures_manifest_cli_tamper.py
Health/tests/test_fixtures_manifest_cli_unsorted.py
Health/tests/test_fixtures_manifest_cli_orphan.py
Health/tests/test_fixtures_manifest_cli_missing.py
"

export PYTHONDONTWRITEBYTECODE=1

failures=0
ran=0

for rel_test in $TESTS; do
  abs_test="${REPO_ROOT}/${rel_test}"
  if [ -L "${abs_test}" ] || [ ! -f "${abs_test}" ]; then
    printf 'FAIL missing or symlinked test file: %s\n' "${rel_test}" >&2
    failures=$((failures + 1))
    continue
  fi

  module_name=$(printf '%s' "${rel_test%.py}" | tr '/' '.')

  ran=$((ran + 1))
  printf '==> Running %s\n' "${rel_test}"
  set +e
  (
    cd "${REPO_ROOT}"
    python3 -m unittest "${module_name}" -v
  )
  rc=$?
  set -e

  if [ "${rc}" -ne 0 ]; then
    printf 'FAIL %s (exit=%d)\n' "${rel_test}" "${rc}" >&2
    failures=$((failures + 1))
  else
    printf 'PASS %s (exit=0)\n' "${rel_test}"
  fi
done

printf 'Summary: ran=%d failures=%d\n' "${ran}" "${failures}"

if [ "${ran}" -eq 0 ] || [ "${failures}" -ne 0 ]; then
  exit 1
fi
