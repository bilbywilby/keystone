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
TMP="${TMPDIR:-/tmp}/wc_api_smoke.$$.json"
TMP2="${TMPDIR:-/tmp}/wc_snapshot_smoke.$$.json"
TMP3="${TMPDIR:-/tmp}/wc_actions.$$.json"
cleanup() { rm -f "$TMP" "$TMP2" "$TMP3"; }
trap cleanup EXIT INT TERM
python3 -m unittest wildcards.tests.test_wc_scaffold wildcards.tests.test_wc_api wildcards.tests.test_m3_wildcards wildcards.tests.test_new_10_wildcards wildcards.tests.test_new_10_n_wildcards wildcards.tests.test_adversarial_wc wildcards.tests.test_new_10_wave2 wildcards.tests.test_mutation_fuzzer -v
echo '{"value":"12.34"}' | sh scripts/wc_api.sh --action to_cents >"$TMP"
TMP="$TMP" python3 - <<'PY2'
import json, os
d=json.load(open(os.environ['TMP']))
assert d['result']['cents']==1234
print('wc_api smoke ok')
PY2
sh scripts/wc_api.sh --action wildcard_contract_snapshot >"$TMP2"
TMP="$TMP2" python3 - <<'PY2'
import json, os
d=json.load(open(os.environ['TMP']))['result']
assert d['schema_version']=='1.1'
assert d['replay_ok'] is True
assert 'wildcard_contract_snapshot' in d['actions']
print('wc_snapshot smoke ok')
PY2

python3 -m wildcards.wc_api --list-actions >"$TMP3"
TMP="$TMP3" python3 - <<'PY2'
import json, os
d=json.load(open(os.environ['TMP']))
assert d['ok'] is True
assert 'to_cents' in d['actions']
assert d['action_count'] == len(set(d['actions']))
print('wc_list_actions smoke ok')
PY2

# Optional tamper-evident replay ledger (append-only JSONL hash chain).
if [ "${WC_LEDGER_DIR:-}" != "" ]; then
  mkdir -p "$WC_LEDGER_DIR"
  chmod 0700 "$WC_LEDGER_DIR" 2>/dev/null || true
  LEDGER="$WC_LEDGER_DIR/wc_replay_ledger.jsonl"
  [ -f "$LEDGER" ] || : > "$LEDGER"
  chmod 0600 "$LEDGER" 2>/dev/null || true
  export LEDGER
  python3 - <<'PY3'
import datetime, hashlib, json, os, subprocess
ledger=os.environ['LEDGER']
prev='0'*64
if os.path.exists(ledger) and os.path.getsize(ledger) > 0:
    with open(ledger,'rb') as f:
        for line in f:
            if line.strip():
                prev=json.loads(line.decode('utf-8')).get('entry_hash',prev)
commit=subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip()
entry={
  'ts_utc': datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z'),
  'commit_sha': commit,
  'action': 'wc_replay_check',
  'status': 'ok',
  'prev_hash': prev,
}
payload=json.dumps(entry, sort_keys=True, separators=(',',':')).encode('utf-8')
entry['entry_hash']=hashlib.sha256(prev.encode('utf-8')+b'\n'+payload).hexdigest()
with open(ledger,'ab') as f:
    f.write(json.dumps(entry, sort_keys=True, separators=(',',':')).encode('utf-8')+b'\n')
    f.flush(); os.fsync(f.fileno())
print('wc_replay ledger appended')
PY3
fi
