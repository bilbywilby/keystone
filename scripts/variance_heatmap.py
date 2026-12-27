#!/usr/bin/env python3
"""Variance heatmap exporter (stdlib-only).

Aggregates billed-vs-allowed-vs-paid variance by rating area / payer bucket / code.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_rows(path: Path) -> list[dict[str, Any]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict) and isinstance(obj.get("rows"), list):
        return obj["rows"]
    if isinstance(obj, dict):
        return [obj]
    raise ValueError("unsupported input")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    rows = load_rows(Path(args.input))
    groups: dict[tuple, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = (
            str(row.get("rating_area") or ""),
            str(row.get("payer_bucket") or ""),
            str(row.get("code") or row.get("cpt_code") or row.get("hcpcs") or ""),
        )
        g = groups.setdefault(key, {"rating_area": key[0], "payer_bucket": key[1], "code": key[2], "count": 0, "billed_sum": 0.0, "allowed_sum": 0.0, "paid_sum": 0.0})
        g["count"] += 1
        for src, dst in [("billed_amount", "billed_sum"), ("allowed_amount", "allowed_sum"), ("paid_amount", "paid_sum")]:
            try:
                g[dst] = round(g[dst] + float(row.get(src, 0) or 0), 2)
            except Exception:
                pass
    cells = []
    for g in groups.values():
        billed = g["billed_sum"]
        allowed = g["allowed_sum"]
        paid = g["paid_sum"]
        g["variance_billed_minus_allowed"] = round(billed - allowed, 2)
        g["variance_allowed_minus_paid"] = round(allowed - paid, 2)
        g["variance_billed_minus_paid"] = round(billed - paid, 2)
        cells.append(g)
    cells.sort(key=lambda x: (-abs(x["variance_billed_minus_allowed"]), x["rating_area"], x["payer_bucket"], x["code"]))
    report = {"input_rows": len(rows), "groups": len(cells), "cells": cells}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "out": args.out, "groups": len(cells)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
