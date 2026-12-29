"""#1 Differential fee-schedule/edit-pack diff oracle (stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from typing import Any, Dict, List


def _canon_rows(rows: List[Dict[str, Any]], key_fields: List[str]) -> Dict[str, Dict[str, Any]]:
    out = {}
    for idx, r in enumerate(rows or []):
        if not isinstance(r, dict):
            raise TypeError(f"row {idx} must be object")
        key = "|".join(str(r.get(k, "")) for k in key_fields)
        out[key] = r
    return out


def diff_packs(old_rows: List[Dict[str, Any]], new_rows: List[Dict[str, Any]], *, key_fields: List[str], amount_fields: List[str] | None = None) -> Dict[str, Any]:
    amount_fields = amount_fields or []
    a = _canon_rows(old_rows, key_fields)
    b = _canon_rows(new_rows, key_fields)
    added, removed, changed = [], [], []
    for k in sorted(set(a) | set(b)):
        if k not in a:
            added.append({"key": k, "row": b[k]})
        elif k not in b:
            removed.append({"key": k, "row": a[k]})
        elif a[k] != b[k]:
            delta = {}
            for f in amount_fields:
                if f in a[k] or f in b[k]:
                    av = a[k].get(f, "0")
                    bv = b[k].get(f, "0")
                    for label, val in (("old", av), ("new", bv)):
                        if isinstance(val, (bool, float)):
                            raise TypeError(f"{f} {label} must be int/str/Decimal cents, got {type(val).__name__}")
                    try:
                        delta[f] = str(Decimal(str(bv)) - Decimal(str(av)))
                    except Exception:
                        delta[f] = {"old": av, "new": bv}
            changed.append({"key": k, "old": a[k], "new": b[k], "amount_delta": delta})
    payload = {"key_fields": key_fields, "amount_fields": amount_fields, "added": added, "removed": removed, "changed": changed}
    payload["digest"] = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
    payload["summary"] = {"added": len(added), "removed": len(removed), "changed": len(changed)}
    return payload
