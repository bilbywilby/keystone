#!/usr/bin/env python3
"""Generate synthetic boundary claim fixtures for robustness testing (stdlib-only, NO PHI)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out-dir', required=True)
    args = ap.parse_args(argv)
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    base = {
        "schema_version":"1.0.0","claim_id":"SYNTH-001","date_of_service":"2026-01-15","place_of_service":"11",
        "provider":{"name":"SYNTH PROVIDER","npi":"0000000000"},"patient":{"name":"SYNTH PATIENT","id":"SYNTH"},
        "coverage":{"plan_type":"PPO"},
        "lines":[{"cpt":"99213","billed_cents":10000,"allowed_cents":5000,"paid_cents":4000,"patient_responsibility_cents":1000}],
        "source":{"name":"synthetic","trusted":False,"notes":"SYNTHETIC BOUNDARY TEST - NOT REAL PHI"}
    }
    cases = {
        "boundary_variance_14_99.json": {**base, "lines":[{**base["lines"][0], "billed_cents":11499, "allowed_cents":10000}]},
        "boundary_variance_40.json": {**base, "lines":[{**base["lines"][0], "billed_cents":14000, "allowed_cents":10000}]},
        "expired_code_placeholder.json": {**base, "lines":[{**base["lines"][0], "cpt":"00000"}]},
        "zero_amounts.json": {**base, "lines":[{**base["lines"][0], "billed_cents":0, "allowed_cents":0, "paid_cents":0, "patient_responsibility_cents":0}]},
    }
    for name, obj in cases.items():
        (out/name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps({'ok':True,'out_dir':str(out),'files':sorted(cases.keys()),'synthetic':True}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
