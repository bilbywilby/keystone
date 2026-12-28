#!/usr/bin/env python3
"""Deterministic adversarial claim/EOB fuzz harness (stdlib-only)."""
from __future__ import annotations
import argparse, json, random, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from pathlib import Path

def mutations(seed=42):
    rnd = random.Random(seed)
    base = {"record_id":"R1","policy_id":"P1","service_date":"2025-01-15","billed_amount":100.0,"allowed_amount":80.0,"paid_amount":60.0,"carc_code":"CO-45","rating_area":"RA1","payer_bucket":"commercial","code":"99213"}
    cases = []
    cases.append(("negative_amount", {**base, "billed_amount": -1}))
    cases.append(("huge_amount", {**base, "billed_amount": 10**12}))
    cases.append(("float_edge", {**base, "billed_amount": 0.1+0.2}))
    cases.append(("homoglyph_name", {**base, "patient_name": "J\u0430ne Dоe"})) # Cyrillic a/o
    cases.append(("zwsp_id", {**base, "member_id": "MEM\u200b123"}))
    cases.append(("duplicate_line", {**base, "duplicate_line": True}))
    cases.append(("out_of_order_dates", {**base, "service_date": "2099-01-01"}))
    cases.append(("nested_pii", {**base, "meta": {"contact": {"email": "x@example.test"}}}))
    # random field noise
    for i in range(5):
        m = dict(base)
        m["billed_amount"] = rnd.choice([0, -0.01, 1e9, "100"])
        m["carc_code"] = rnd.choice(["CO-45", "CO\u200b-45", "co-45"])
        cases.append((f"random_{i}", m))
    return cases


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--check-redaction", action="store_true", help="Also run intake_redact on each case and report blocked keys.")
    ap.add_argument("--check-packet-gate", action="store_true", help="Also attempt bundle_reviewer_packet JSON gate on each case (fail-closed/no-crash).")
    args = ap.parse_args(argv)
    cases = [{"name": n, "payload": p} for n,p in mutations()]
    if args.check_redaction:
        from Health.src.intake_redact import redact_payload
        for c in cases:
            clean, blocked = redact_payload(c["payload"])
            c["redaction_blocked"] = blocked
            c["redacted_json"] = json.dumps(clean, sort_keys=True)
    if args.check_packet_gate:
        import subprocess, tempfile, os
        for c in cases:
            td = tempfile.mkdtemp(prefix="fuzzpkt_")
            try:
                inp = Path(td) / "case.json"
                inp.write_text(json.dumps(c["payload"]), encoding="utf-8")
                out = Path(td) / "out"
                refs = ROOT / "Health/resources/REFERENCES.csv"
                # packet bundler expects letter/ref handling; test JSON gate via direct bundle call
                cmd = [sys.executable, str(ROOT/"scripts/bundle_reviewer_packet.py"), "--out-dir", str(out), "--references", str(refs), "--write-redacted-json", str(inp)]
                proc = subprocess.run(cmd, capture_output=True, text=True)
                c["packet_gate_rc"] = proc.returncode
                c["packet_gate_ok"] = proc.returncode == 0
                # must not crash/traceback
                c["packet_gate_crashed"] = "Traceback" in ((proc.stdout or "") + (proc.stderr or ""))
            finally:
                import shutil
                shutil.rmtree(td, ignore_errors=True)
    Path(args.out).write_text(json.dumps({"ok": True, "cases": cases, "count": len(cases)}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok":True,"count":len(cases),"checked_redaction":bool(args.check_redaction),"checked_packet_gate":bool(args.check_packet_gate)}, ensure_ascii=False))
    return 0

if __name__=='__main__':
    raise SystemExit(main())
