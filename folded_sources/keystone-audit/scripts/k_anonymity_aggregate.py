#!/usr/bin/env python3
"""k-anonymous aggregate exporter (stdlib-only).

Reads sanitized claim-like JSON records, drops row identifiers, aggregates by
allowed dimensions, and suppresses small cells (default k>=11, minimum 5).
No network, no raw PII output.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_DIMS = ("rating_area", "payer_bucket", "carc_code", "variance_band")
DROP_KEYS = {
    "record_id", "policy_id", "member_id", "member_id_token", "patient_name", "patient_name_token",
    "ssn", "ssn_token", "dob", "dob_token", "mrn", "mrn_token", "address", "phone", "email",
    "name", "claim_number", "account_number",
}


def _hmac_token(value: str, *, salt: str) -> str:
    return hashlib.sha256((salt + "\x00" + value).encode("utf-8")).hexdigest()


def sanitize_row(row: dict[str, Any], *, salt: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        lk = k.lower()
        if lk in DROP_KEYS or any(x in lk for x in ("name", "ssn", "dob", "member", "mrn", "address", "phone", "email", "account")):
            # do not emit raw or tokenized identifiers in aggregate export
            continue
        out[k] = v
    # keep only allowed dims + numeric measures
    clean = {}
    for dim in ALLOWED_DIMS:
        if dim in out:
            clean[dim] = out[dim]
    for k in ("denied", "billed_amount", "allowed_amount", "paid_amount", "variance_amount"):
        if k in out:
            clean[k] = out[k]
    return clean


def load_rows(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        # JSONL fallback
        rows = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
        return rows
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict) and isinstance(obj.get("rows"), list):
        return obj["rows"]
    if isinstance(obj, dict):
        return [obj]
    raise ValueError("unsupported input format")


def aggregate(rows: list[dict[str, Any]], *, k: int) -> dict[str, Any]:
    groups: dict[tuple, dict[str, Any]] = {}
    for row in rows:
        key = tuple(str(row.get(dim, "")) for dim in ALLOWED_DIMS)
        g = groups.setdefault(key, {"count": 0, "denied_count": 0, "billed_sum": 0.0, "allowed_sum": 0.0, "paid_sum": 0.0, "variance_sum": 0.0})
        g["count"] += 1
        if bool(row.get("denied")):
            g["denied_count"] += 1
        for src, dst in [("billed_amount", "billed_sum"), ("allowed_amount", "allowed_sum"), ("paid_amount", "paid_sum"), ("variance_amount", "variance_sum")]:
            try:
                g[dst] += float(row.get(src, 0) or 0)
            except Exception:
                pass

    cells = []
    suppressed = 0
    for key, g in sorted(groups.items()):
        if g["count"] < k:
            suppressed += 1
            cells.append({
                **{dim: key[i] for i, dim in enumerate(ALLOWED_DIMS)},
                "count": "<k",
                "suppressed": True,
            })
            continue
        cells.append({
            **{dim: key[i] for i, dim in enumerate(ALLOWED_DIMS)},
            "count": g["count"],
            "denied_count": g["denied_count"],
            "denial_rate": round(g["denied_count"] / g["count"], 6) if g["count"] else 0.0,
            "billed_sum": round(g["billed_sum"], 2),
            "allowed_sum": round(g["allowed_sum"], 2),
            "paid_sum": round(g["paid_sum"], 2),
            "variance_sum": round(g["variance_sum"], 2),
            "suppressed": False,
        })
    return {"k": k, "input_rows": len(rows), "groups": len(groups), "suppressed_groups": suppressed, "cells": cells}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--k", type=int, default=11)
    ap.add_argument("--salt", default="keystone-local-default-salt")
    args = ap.parse_args(argv)
    if args.k < 5:
        print(json.dumps({"ok": False, "error": "k must be >= 5"}), file=sys.stderr)
        return 2
    rows = load_rows(Path(args.input))
    sanitized = [sanitize_row(r, salt=args.salt) for r in rows]
    report = aggregate(sanitized, k=args.k)
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "out": args.out, "k": args.k, "groups": report["groups"], "suppressed_groups": report["suppressed_groups"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
