"""Provenance-attested rate/rule-pack diff oracle (stdlib-only).

Compares incoming vs prior pack snapshots by canonical Decimal deltas.
Flags missing codes and outlier jumps before activation.
Fails closed in verified mode when provenance metadata is missing/mismatched.
"""
from __future__ import annotations

import hashlib
import json
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Mapping, Optional

__all__ = ["diff_rate_pack", "require_pack_provenance"]


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256(obj: Any) -> str:
    return hashlib.sha256(_canon(obj).encode("utf-8")).hexdigest()


def _dec(value: Any, field: str) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field} not a valid decimal: {value!r}") from exc
    if not d.is_finite():
        raise ValueError(f"{field} must be finite")
    return d


def require_pack_provenance(pack: Mapping[str, Any], *, verified_mode: bool) -> Dict[str, Any]:
    """Validate required provenance metadata. Fail closed in verified mode."""
    required = ["pack_id", "version", "effective_date", "source_uri", "sha256"]
    missing = [k for k in required if not pack.get(k)]
    meta = {k: pack.get(k) for k in required}
    meta["provenance"] = (pack.get("metadata") or {}).get("provenance")
    if verified_mode and missing:
        raise ValueError("unverified/missing pack provenance: " + ",".join(missing))
    if verified_mode and meta["provenance"] == "UNVERIFIED_PLACEHOLDER":
        raise ValueError("unverified placeholder pack not allowed in verified mode")
    # if sha256 provided, verify it binds the rates payload
    if pack.get("sha256") and isinstance(pack.get("rates"), dict):
        actual = _sha256(pack["rates"])
        if str(pack["sha256"]) != actual:
            if verified_mode:
                raise ValueError("pack sha256 mismatch")
            return {"ok": False, "missing": missing, "sha256_mismatch": True, "actual_sha256": actual}
    return {"ok": len(missing) == 0, "missing": missing, "sha256_mismatch": False}


def diff_rate_pack(
    prior: Mapping[str, Any],
    incoming: Mapping[str, Any],
    *,
    max_jump_pct: str = "10",
    verified_mode: bool = False,
) -> Dict[str, Any]:
    """Diff two rate packs.

    Packs shape: {"pack_id","version","effective_date","source_uri","sha256","metadata","rates":{code: decimal}}
    rates values are decimals/strings/ints (no floats).
    """
    require_pack_provenance(prior, verified_mode=verified_mode)
    require_pack_provenance(incoming, verified_mode=verified_mode)
    prior_rates = prior.get("rates") or {}
    incoming_rates = incoming.get("rates") or {}
    if not isinstance(prior_rates, dict) or not isinstance(incoming_rates, dict):
        raise ValueError("rates must be dicts")
    threshold = _dec(max_jump_pct, "max_jump_pct")
    if threshold < 0:
        raise ValueError("max_jump_pct must be non-negative")

    prior_keys = set(prior_rates.keys())
    incoming_keys = set(incoming_rates.keys())
    added = sorted(incoming_keys - prior_keys)
    removed = sorted(prior_keys - incoming_keys)
    changed: list[Dict[str, Any]] = []
    outliers: list[Dict[str, Any]] = []
    for code in sorted(prior_keys & incoming_keys):
        old = _dec(prior_rates[code], f"prior[{code}]")
        new = _dec(incoming_rates[code], f"incoming[{code}]")
        if old == new:
            continue
        delta = new - old
        pct = (abs(delta) / abs(old) * Decimal("100")) if old != 0 else None
        row = {
            "code": code,
            "old": str(old),
            "new": str(new),
            "delta": str(delta),
            "pct": str(pct) if pct is not None else None,
        }
        changed.append(row)
        if pct is None or pct > threshold:
            outliers.append(row)

    report = {
        "schema_version": "1.0",
        "ok": len(outliers) == 0 and len(removed) == 0,
        "prior_pack_id": prior.get("pack_id"),
        "incoming_pack_id": incoming.get("pack_id"),
        "added": added,
        "removed": removed,
        "changed": changed,
        "outliers": outliers,
        "max_jump_pct": str(threshold),
        "summary": f"added={len(added)} removed={len(removed)} changed={len(changed)} outliers={len(outliers)}",
    }
    return report
