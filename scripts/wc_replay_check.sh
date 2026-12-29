#!/usr/bin/env sh
set -eu
umask 077

# Purpose: Run wildcard golden replay + scaffold tests (stdlib-only).
# Use case: Quick local/CI check for wc01-wc10 + M3 wildcard modules.
# Example: sh scripts/wc_replay_check.sh
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"
PYTHONPATH="${REPO_ROOT}:${REPO_ROOT}/Health/src${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
python3 -m unittest wildcards.tests.test_wc_scaffold wildcards.tests.test_wc_api wildcards.tests.test_m3_wildcards wildcards.tests.test_new_10_wildcards wildcards.tests.test_new_10_n_wildcards -v
TMP="${TMPDIR:-/tmp}/wc_api_smoke.$$.json"
echo '{"value":"12.34"}' | sh scripts/wc_api.sh --action to_cents >"$TMP"
TMP="$TMP" python3 - <<'PY2'
import json, os
d=json.load(open(os.environ['TMP']))
assert d['result']['cents']==1234
print('wc_api smoke ok')
PY2
rm -f "$TMP"
TMP2="${TMPDIR:-/tmp}/wc_snapshot_smoke.$$.json"
sh scripts/wc_api.sh --action wildcard_contract_snapshot >"$TMP2"
TMP="$TMP2" python3 - <<'PY2'
import json, os
d=json.load(open(os.environ['TMP']))['result']
assert d['schema_version']=='1.1'
assert d['replay_ok'] is True
assert 'wildcard_contract_snapshot' in d['actions']
print('wc_snapshot smoke ok')
PY2
rm -f "$TMP2"

python3 -m wildcards.wc_api --list-actions >"${TMPDIR:-/tmp}/wc_actions.$$.json"
TMP="${TMPDIR:-/tmp}/wc_actions.$$.json" python3 - <<'PY2'
import json, os
d=json.load(open(os.environ['TMP']))
assert d['ok'] is True
assert 'to_cents' in d['actions']
assert d['action_count'] == len(set(d['actions']))
print('wc_list_actions smoke ok')
PY2
rm -f "${TMPDIR:-/tmp}/wc_actions.$$.json"
