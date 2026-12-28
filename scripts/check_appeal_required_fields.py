#!/usr/bin/env python3
"""Fail-closed required-field blocker for appeal packets (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

REQUIRED = ["claim_number","service_date","billed_amount","denial_code"]

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="JSON object with appeal fields")
    ap.add_argument("--required", default=",".join(REQUIRED), help="Comma-separated required field names")
    args = ap.parse_args(argv)
    obj = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        print(json.dumps({"ok": False, "errors":[{"code":"NOT_OBJECT"}]})); return 2
    required = [x.strip() for x in args.required.split(",") if x.strip()]
    missing = [k for k in required if obj.get(k) in (None, "", [])]
    print(json.dumps({"ok": not missing, "missing": missing, "required": required}, indent=2, ensure_ascii=False))
    return 0 if not missing else 1

if __name__ == "__main__":
    raise SystemExit(main())
