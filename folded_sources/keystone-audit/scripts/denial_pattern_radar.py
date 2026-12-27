#!/usr/bin/env python3
"""Aggregate denial patterns (CARC/RARC/denial reason) from sanitized ledgers (stdlib-only)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_rows(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    obj = json.loads(text)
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
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args(argv)

    rows = load_rows(Path(args.input))
    by_carc: dict[str, dict[str, Any]] = {}
    by_rarc: dict[str, dict[str, Any]] = {}
    total = 0
    denied = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        total += 1
        carc = str(row.get("carc_code") or row.get("carc") or "").strip() or "(none)"
        rarc = str(row.get("rarc_code") or row.get("rarc") or "").strip() or "(none)"
        is_denied = bool(row.get("denied")) or str(row.get("status", "")).lower() in {"denied", "reject", "rejected"}
        amount = 0.0
        for k in ("billed_amount", "variance_amount", "amount"):
            try:
                if row.get(k) is not None:
                    amount = float(row.get(k) or 0)
                    break
            except Exception:
                pass
        if is_denied:
            denied += 1
        c = by_carc.setdefault(carc, {"code": carc, "count": 0, "denied_count": 0, "amount_sum": 0.0})
        c["count"] += 1
        c["amount_sum"] = round(c["amount_sum"] + amount, 2)
        if is_denied:
            c["denied_count"] += 1
        r = by_rarc.setdefault(rarc, {"code": rarc, "count": 0, "denied_count": 0, "amount_sum": 0.0})
        r["count"] += 1
        r["amount_sum"] = round(r["amount_sum"] + amount, 2)
        if is_denied:
            r["denied_count"] += 1

    def topn(d):
        return sorted(d.values(), key=lambda x: (-x["count"], -x["denied_count"], x["code"]))[:args.top]

    report = {
        "input_rows": total,
        "denied_rows": denied,
        "denial_rate": round((denied / total), 6) if total else 0.0,
        "top_carc": topn(by_carc),
        "top_rarc": topn(by_rarc),
    }
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "out": args.out, "rows": total, "denied_rows": denied}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
