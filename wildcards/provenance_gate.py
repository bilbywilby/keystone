from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional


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


def load_provenance_policy(path: Path) -> Dict[str, Any]:
    policy = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(policy, dict):
        raise ValueError("provenance policy must be a JSON object")
    # minimal schema
    for key in ("schema_version", "allowed_provenance_prefixes"):
        if key not in policy:
            raise ValueError(f"missing policy key: {key}")
    if not isinstance(policy.get("allowed_provenance_prefixes"), list):
        raise ValueError("allowed_provenance_prefixes must be list")
    return policy


def verified_mode_violations(report: Dict[str, Any], *, policy: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
    """Return provenance violations for verified mode. Empty means pass."""
    if not isinstance(report, dict):
        return [{"path": "", "value": "", "reason": "REPORT_NOT_DICT"}]
    out: List[Dict[str, str]] = []
    _walk(report, "", out)
    # policy-based field checks
    if policy is not None:
        allowed = tuple(policy.get("allowed_provenance_prefixes") or [])
        required_fields = policy.get("required_provenance_fields") or []
        # collect provenance field values
        found = {}
        def _collect(obj: Any, path: str) -> None:
            if isinstance(obj, dict):
                for k,v in obj.items():
                    p = f"{path}.{k}" if path else str(k)
                    key = str(k).lower()
                    if isinstance(v, str) and (key == "provenance" or key.endswith("_provenance")):
                        found[p] = v
                    _collect(v, p)
            elif isinstance(obj, list):
                for i,v in enumerate(obj): _collect(v, f"{path}[{i}]")
        _collect(report, "")
        for req in required_fields:
            if not any(p.endswith(req) or p == req for p in found):
                out.append({"path": req, "value": "", "reason": "MISSING_REQUIRED_PROVENANCE_FIELD"})
        for pth, val in found.items():
            if allowed and not any(val.startswith(prefix) for prefix in allowed):
                out.append({"path": pth, "value": val, "reason": "PROVENANCE_NOT_ALLOWED"})
    # de-dupe
    seen = set()
    uniq = []
    for item in out:
        key = (item["path"], item["value"], item["reason"])
        if key not in seen:
            seen.add(key)
            uniq.append(item)
    return uniq
