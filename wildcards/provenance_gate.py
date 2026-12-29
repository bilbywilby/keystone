"""Field-specific provenance gate for verified mode (stdlib-only).

Fail-closed: returns reasons when unverified provenance/placeholders are present.
"""
from __future__ import annotations

from typing import Any, Dict, List


UNVERIFIED_MARKERS = {"UNVERIFIED", "UNVERIFIED_PLACEHOLDER", "UNVERIFIED_POLICY_FIXTURE", "UNVERIFIED_CONTRACT_TERM"}


def _walk(obj: Any, path: str, out: List[Dict[str, str]]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else str(k)
            key = str(k).lower()
            if isinstance(v, str):
                upper = v.upper()
                is_prov_field = key == "provenance" or key.endswith("_provenance") or key.endswith("_rule_id") or key == "rule_id"
                if any(m in upper for m in UNVERIFIED_MARKERS):
                    reason = "UNVERIFIED_PROVENANCE_FIELD" if is_prov_field else "UNVERIFIED_MARKER"
                    out.append({"path": p, "value": v, "reason": reason})
            else:
                _walk(v, p, out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _walk(v, f"{path}[{i}]", out)


def verified_mode_violations(report: Dict[str, Any]) -> List[Dict[str, str]]:
    """Return provenance violations for verified mode. Empty means pass."""
    if not isinstance(report, dict):
        return [{"path": "", "value": "", "reason": "REPORT_NOT_DICT"}]
    out: List[Dict[str, str]] = []
    _walk(report, "", out)
    # de-dupe
    seen = set()
    uniq = []
    for item in out:
        key = (item["path"], item["value"], item["reason"])
        if key not in seen:
            seen.add(key)
            uniq.append(item)
    return uniq
