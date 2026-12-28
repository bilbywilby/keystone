#!/usr/bin/env python3
"""Validate REFERENCES.csv format (stdlib-only, offline by default)."""
from __future__ import annotations
import argparse, csv, json, re
from pathlib import Path

REQUIRED = {"ref_id","doc_type","description","where_to_get"}
URL_RE = re.compile(r"^https://\S+$")

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--references", required=True)
    args = ap.parse_args(argv)
    p = Path(args.references)
    errors = []
    with p.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = set(reader.fieldnames or [])
        missing = sorted(REQUIRED - fields)
        if missing:
            errors.append({"code":"MISSING_COLUMNS","missing":missing})
        seen=set()
        for i,row in enumerate(reader, start=2):
            rid=(row.get("ref_id") or "").strip()
            if not rid:
                errors.append({"code":"MISSING_REF_ID","line":i})
            elif rid in seen:
                errors.append({"code":"DUPLICATE_REF_ID","line":i,"ref_id":rid})
            else:
                seen.add(rid)
            wt=(row.get("where_to_get") or "").strip()
            if wt and (wt.startswith("http://")):
                errors.append({"code":"INSECURE_URL","line":i,"ref_id":rid})
            # allow https, local paths, or descriptive text; just flag empty
            if not wt:
                errors.append({"code":"MISSING_WHERE_TO_GET","line":i,"ref_id":rid})
    print(json.dumps({"ok": not errors, "references": str(p), "errors": errors}, indent=2, ensure_ascii=False))
    return 0 if not errors else 1

if __name__ == "__main__":
    raise SystemExit(main())
