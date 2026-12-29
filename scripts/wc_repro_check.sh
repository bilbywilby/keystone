#!/usr/bin/env sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$ROOT"

python3 scripts/check_wc_contract.py --require-reason-key
python3 scripts/check_wildcards_stdlib_purity.py
python3 -m unittest discover -s wildcards/tests -p 'test_wc_api.py' -v
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT INT TERM
python3 scripts/build_wc_proof_bundle.py --no-snapshot >"$tmp"
python3 -m json.tool "$tmp" >/dev/null
echo "wc_repro_check: ok"
