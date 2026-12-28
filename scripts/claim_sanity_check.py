#!/usr/bin/env python3
"""Claim sanity checks: duplicate candidates + amount anomalies (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    rows = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise SystemExit("input must be a JSON list")
    findings = []
    seen = {}
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            findings.append({"code":"INVALID_ROW","index":i,"message":"row is not an object"})
            continue
        # duplicate candidate: same provider + service_date + billed_amount + code
        key = (str(r.get("provider","")), str(r.get("service_date","")), str(r.get("billed_amount","")), str(r.get("code","")))
        if all(key):
            if key in seen:
                findings.append({"code":"DUPLICATE_CLAIM_CANDIDATE","index":i,"first_index":seen[key],"key":{"provider":key[0],"service_date":key[1],"billed_amount":key[2],"code":key[3]}})
            else:
                seen[key] = i
        try:
            billed = float(r.get("billed_amount")) if r.get("billed_amount") not in (None, "") else None
            allowed = float(r.get("allowed_amount")) if r.get("allowed_amount") not in (None, "") else None
            paid = float(r.get("paid_amount")) if r.get("paid_amount") not in (None, "") else None
        except Exception:
            findings.append({"code":"AMOUNT_PARSE_ERROR","index":i})
            continue
        if billed is not None and allowed is not None and allowed > billed:
            findings.append({"code":"ALLOWED_EXCEEDS_BILLED","index":i,"billed_amount":billed,"allowed_amount":allowed})
        if billed is not None and billed < 0:
            findings.append({"code":"NEGATIVE_BILLED_AMOUNT","index":i,"billed_amount":billed})
        if paid is not None and paid < 0:
            findings.append({"code":"NEGATIVE_PAID_AMOUNT","index":i,"paid_amount":paid})
        if paid is not None and allowed is not None and paid > allowed:
            findings.append({"code":"PAID_EXCEEDS_ALLOWED","index":i,"paid_amount":paid,"allowed_amount":allowed})
    report = {"ok": True, "rows": len(rows), "finding_count": len(findings), "findings": findings}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok":True,"rows":len(rows),"findings":len(findings)}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
