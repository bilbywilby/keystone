#!/usr/bin/env python3
"""Build deterministic Statute Radar snapshot JSON for UI/CLI (stdlib-only).

Input JSON shape:
{
  "as_of": "2026-12-27",            # required (deterministic; no system clock)
  "is_spanish": false,
  "items": [
    {
      "id": "sol-1",
      "citation": "42 Pa.C.S. § 5525(a)",
      "title_en": "...", "title_es": "...",
      "summary_en": "...", "summary_es": "...",
      "category": "SOL_TOLLING|NO_SURPRISES_ACT|PA_PROTECTION|ECA_MORATORIUM",
      "severity": "CRITICAL|WARNING|INFO",
      "claim_date_iso": "2026-01-01",
      "deadline_iso": "2027-01-01",    # optional
      "is_tolling_active": false,
      "affected_amount_cents": 12345,
      "is_acknowledged": false
    }
  ]
}
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

ALLOWED_CATEGORIES = {"SOL_TOLLING", "NO_SURPRISES_ACT", "PA_PROTECTION", "ECA_MORATORIUM"}
ALLOWED_SEVERITY = {"CRITICAL", "WARNING", "INFO"}


def _days_remaining(as_of: str, deadline_iso: str | None) -> int | None:
    if not deadline_iso:
        return None
    return (date.fromisoformat(deadline_iso) - date.fromisoformat(as_of)).days


def _norm_item(item: dict, as_of: str) -> dict:
    missing = [k for k in ("id", "citation", "category", "severity", "claim_date_iso") if not str(item.get(k, "")).strip()]
    if missing:
        raise ValueError(f"missing required fields: {missing}")
    category = str(item["category"]).strip().upper()
    severity = str(item["severity"]).strip().upper()
    if category not in ALLOWED_CATEGORIES:
        raise ValueError(f"invalid category: {category}")
    if severity not in ALLOWED_SEVERITY:
        raise ValueError(f"invalid severity: {severity}")
    # validate dates
    date.fromisoformat(str(item["claim_date_iso"]))
    deadline = item.get("deadline_iso")
    if deadline:
        date.fromisoformat(str(deadline))
    cents = item.get("affected_amount_cents", 0)
    if isinstance(cents, bool) or not isinstance(cents, int):
        raise ValueError("affected_amount_cents must be int cents")
    return {
        "id": str(item["id"]),
        "citation": str(item["citation"]),
        "title_en": str(item.get("title_en", "")),
        "title_es": str(item.get("title_es", "")),
        "summary_en": str(item.get("summary_en", "")),
        "summary_es": str(item.get("summary_es", "")),
        "category": category,
        "severity": severity,
        "claim_date_iso": str(item["claim_date_iso"]),
        "deadline_iso": str(deadline) if deadline else None,
        "days_remaining": _days_remaining(as_of, str(deadline) if deadline else None),
        "is_tolling_active": bool(item.get("is_tolling_active", False)),
        "affected_amount_cents": cents,
        "is_acknowledged": bool(item.get("is_acknowledged", False)),
    }


def build_snapshot(payload: dict) -> dict:
    as_of = str(payload.get("as_of", "")).strip()
    if not as_of:
        raise ValueError("as_of (YYYY-MM-DD) is required for deterministic output")
    date.fromisoformat(as_of)
    items = payload.get("items", [])
    if not isinstance(items, list):
        raise ValueError("items must be a list")
    flags = [_norm_item(it, as_of) for it in items]
    # deterministic ordering: severity, deadline, id
    sev_rank = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}
    flags.sort(key=lambda f: (sev_rank.get(f["severity"], 9), f["deadline_iso"] or "9999-12-31", f["id"]))
    return {
        "ok": True,
        "as_of": as_of,
        "is_spanish": bool(payload.get("is_spanish", False)),
        "flags": flags,
        "count": len(flags),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    try:
        report = build_snapshot(payload)
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 2
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "count": report["count"], "out": args.out}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
