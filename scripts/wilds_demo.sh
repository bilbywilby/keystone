#!/bin/sh
# Purpose: Demo the wilds scaffold modules (stdlib-only, no PHI).
# Use case: Quick smoke demo of experimental scaffold capabilities.
# Example: sh scripts/wilds_demo.sh
set -eu
umask 077

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"
export PYTHONPATH="$REPO_ROOT/Health/src:${PYTHONPATH:-}"

echo "== Wilds scaffold demo =="
python3 - <<'PY'
from intake_redact import redact_payload
from denial_sim import generate_variants
from appeal_packet_gate import PacketSpec, build_packet_status
from provenance import attach_provenance
from pack_oracle import evaluate_pack
from call_script import script_for
from rule_pack_import import verify_pack_bytes
from unknowns_ledger import build_unknowns_ledger
from benefit_bunching import simulate_timing
import hashlib, json

clean, dropped = redact_payload({"member_id":"X123","claim_code":"CO-16","allowed_cents":12500})
print("redact:", json.dumps({"clean":clean,"dropped":dropped}, sort_keys=True))
print("sim:", generate_variants("keystone-beta", 3))
print("appeal_gate:", build_packet_status(PacketSpec("CO-16",("eob","auth"),("eob",))))
print("provenance:", attach_provenance("F1","45 CFR 149.410","excerpt")["excerpt_sha256"][:16])
print("pack_oracle:", evaluate_pack("2026Q4", False, 10, 2))
print("call_script CO-16:", script_for("CO-16")[0])
print("rule_pack_import:", verify_pack_bytes(b"ok", hashlib.sha256(b"ok").hexdigest()))
print("unknowns_ledger:", build_unknowns_ledger({"deductible_remaining_cents":1000})["status"])
print("benefit_bunching:", simulate_timing(allowed_cents=20000, deductible_remaining_cents=5000, oop_remaining_cents=100000, coinsurance_numerator=20, coinsurance_denominator=100)["scenario_now"]["patient_resp_cents"])
PY

echo "demo ok"
