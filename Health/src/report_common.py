"""Shared helpers for plain-English report tools (stdlib-only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def money(cents: Any) -> str:
    if isinstance(cents, int) and not isinstance(cents, bool):
        return f"${cents/100:,.2f}"
    return "unknown"


def load_json_payloads(path: Path) -> list[dict[str, Any]]:
    raw = path.read_text(encoding="utf-8")
    if raw.startswith("\ufeff"):
        raise ValueError("UTF-8 BOM not allowed")
    data = json.loads(raw)
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    raise ValueError("Expected JSON object or list of objects")


def is_raw_claim(payload: dict[str, Any]) -> bool:
    return "claim_summary" not in payload and "findings" not in payload and ("claim_id" in payload or "billed_amount" in payload)
