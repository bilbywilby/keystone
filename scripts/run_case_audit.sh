#!/bin/sh
set -eu
umask 077

# Purpose: One-command real-world case check (validate -> plain report -> optional unknowns gate/VoB prompts).
# Use case: Peepaw/Meemaw or advocate has one claim JSON and wants a safe, clear next-step output.
# Example:
#   sh scripts/run_case_audit.sh Health/fixtures/claim_fixtures_nsa_emergency.json
#   sh scripts/run_case_audit.sh claim.json --unknowns unknowns.jsonl --out-dir /tmp/case_out

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

if [ "$#" -lt 1 ]; then
  echo "Usage: sh scripts/run_case_audit.sh CLAIM.json [--unknowns LEDGER.jsonl] [--out-dir DIR]" >&2
  exit 2
fi

CLAIM="$1"; shift
UNKNOWNS=""
OUT_DIR="${TMPDIR:-/tmp}/keystone_case_out"
while [ "$#" -gt 0 ]; do
  case "$1" in
    --unknowns) UNKNOWNS="$2"; shift 2 ;;
    --out-dir) OUT_DIR="$2"; shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

mkdir -p "$OUT_DIR"
REPORT="$OUT_DIR/report.md"
RECEIPT="$OUT_DIR/receipt.json"
VOB_JSON="$OUT_DIR/vob_prompts.json"
VOB_MD="$OUT_DIR/vob_prompts.md"
GATE_JSON="$OUT_DIR/unknowns_gate.json"
CHECKLIST_MD="$OUT_DIR/evidence_checklist.md"
ACTION_QUEUE_JSON="$OUT_DIR/action_queue.json"

echo "== Keystone case audit =="
echo "claim: $CLAIM"
echo "out_dir: $OUT_DIR"

# 1) Validate + report (existing safe script)
echo ""
echo "[1/3] Validate + plain-English report"
sh scripts/check_my_file.sh "$CLAIM" >"$REPORT"
echo "ok: report -> $REPORT"

# 2) Optional unknowns gate + VoB prompts
if [ -n "$UNKNOWNS" ]; then
  echo ""
  echo "[2/3] Unknowns gate + VoB prompts"
  python3 scripts/gate_unknowns_export.py --ledger "$UNKNOWNS" --json >"$GATE_JSON" || GATE_RC=$?
  GATE_RC=${GATE_RC:-0}
  echo "ok: gate receipt -> $GATE_JSON (exit=$GATE_RC)"
  python3 scripts/generate_vob_prompts.py --ledger "$UNKNOWNS" --format json --out "$VOB_JSON"
  python3 scripts/generate_vob_prompts.py --ledger "$UNKNOWNS" --format md --out "$VOB_MD"
  python3 scripts/make_case_evidence_checklist.py --ledger "$UNKNOWNS" --out "$CHECKLIST_MD"
  python3 scripts/action_queue_report.py --ledger "$UNKNOWNS" --out "$ACTION_QUEUE_JSON"
  echo "ok: vob prompts -> $VOB_JSON / $VOB_MD"
  echo "ok: checklist -> $CHECKLIST_MD"
  echo "ok: action queue -> $ACTION_QUEUE_JSON"
else
  echo ""
  echo "[2/3] Unknowns gate + VoB prompts (skipped: no --unknowns ledger)"
  GATE_RC=0
fi

# 3) Receipt + bundle
echo ""
echo "[3/3] Receipt + bundle"
python3 - "$CLAIM" "$REPORT" "$UNKNOWNS" "$GATE_JSON" "$VOB_JSON" "$VOB_MD" "$GATE_RC" >"$RECEIPT" <<'PY'
import json, os, sys
claim, report, unknowns, gate, vob_json, vob_md, gate_rc = sys.argv[1:8]
obj = {
  "status": "OK" if gate_rc == "0" else "BLOCKED_BY_UNKNOWNS",
  "claim": claim,
  "report_md": report,
  "unknowns_ledger": unknowns or None,
  "gate_receipt": gate if os.path.exists(gate) else None,
  "vob_prompts_json": vob_json if os.path.exists(vob_json) else None,
  "vob_prompts_md": vob_md if os.path.exists(vob_md) else None,
  "gate_exit_code": int(gate_rc),
}
print(json.dumps(obj, indent=2, ensure_ascii=False))
PY
echo "ok: receipt -> $RECEIPT"

PACKET_HTML="$OUT_DIR/case_packet.html"
PACKET_MD="$OUT_DIR/case_packet.md"
EXTRA_ARGS=""
[ -f "$CHECKLIST_MD" ] && EXTRA_ARGS="$EXTRA_ARGS --extra-md $CHECKLIST_MD"
[ -f "$VOB_MD" ] && EXTRA_ARGS="$EXTRA_ARGS --extra-md $VOB_MD"
# shellcheck disable=SC2086
python3 scripts/export_case_packet.py --report "$REPORT" --receipt "$RECEIPT" --out-html "$PACKET_HTML" --out-md "$PACKET_MD" $EXTRA_ARGS >/dev/null
echo "ok: packet -> $PACKET_HTML (Print / Save as PDF in browser)"

BUNDLE_DIR="$OUT_DIR/bundle"
BUNDLE_ARGS="--out-dir $BUNDLE_DIR --file report=$REPORT --file receipt=$RECEIPT --file packet_html=$PACKET_HTML --file packet_md=$PACKET_MD"
[ -f "$GATE_JSON" ] && BUNDLE_ARGS="$BUNDLE_ARGS --file gate=$GATE_JSON"
[ -f "$VOB_JSON" ] && BUNDLE_ARGS="$BUNDLE_ARGS --file vob_json=$VOB_JSON"
[ -f "$VOB_MD" ] && BUNDLE_ARGS="$BUNDLE_ARGS --file vob_md=$VOB_MD"
[ -f "$CHECKLIST_MD" ] && BUNDLE_ARGS="$BUNDLE_ARGS --file checklist=$CHECKLIST_MD"
[ -f "$ACTION_QUEUE_JSON" ] && BUNDLE_ARGS="$BUNDLE_ARGS --file action_queue=$ACTION_QUEUE_JSON"
# shellcheck disable=SC2086
python3 scripts/build_case_bundle.py $BUNDLE_ARGS --note "keystone case audit bundle" >/dev/null
python3 scripts/validate_case_bundle.py --bundle-dir "$BUNDLE_DIR" >/dev/null
echo "ok: bundle -> $BUNDLE_DIR/bundle_manifest.json (verified)"

echo ""
if [ "${GATE_RC:-0}" -ne 0 ]; then
  echo "RESULT: BLOCKED (unresolved HARD_BLOCKs). Do not export appeal/IDR math yet. Use VoB prompts."
  exit 1
fi
echo "RESULT: OK (no unknowns hard-block gate failure). Review report before any external action."
