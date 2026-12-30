"""Deterministic episode rollup for split bills (stdlib-only, integer cents).

Groups itemized lines into episode totals to expose piecemeal billing. Informational only.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple


def _to_cents(v: Any, field: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"{field} must be int cents")
    if v < 0:
        raise ValueError(f"{field} must be >= 0")
    return v


def rollup_episode(*, lines: List[Dict[str, Any]], episode_key_fields: List[str] | None = None) -> Dict[str, Any]:
    fields = list(episode_key_fields or ["claim_id", "date_of_service"])
    if not fields or any(not str(f).strip() for f in fields):
        raise ValueError("episode_key_fields must be non-empty strings")
    episodes: Dict[Tuple[str, ...], Dict[str, Any]] = {}
    issues: List[Dict[str, Any]] = []
    total = 0
    for i, line in enumerate(lines or []):
        if not isinstance(line, dict):
            issues.append({"code": "INVALID_LINE", "index": i})
            continue
        lid = str(line.get("line_id") or f"line_{i+1}")
        try:
            billed = _to_cents(line.get("billed_cents"), "billed_cents")
        except Exception:
            issues.append({"code": "INVALID_CENTS", "line_id": lid})
            continue
        key = tuple(str(line.get(f) or "").strip() for f in fields)
        if any(part == "" for part in key):
            issues.append({"code": "MISSING_EPISODE_KEY", "line_id": lid, "fields": fields})
            continue
        total += billed
        ep = episodes.setdefault(key, {"episode_key": {f: line.get(f) for f in fields}, "line_count": 0, "total_billed_cents": 0, "providers": {}, "codes": []})
        ep["line_count"] += 1
        ep["total_billed_cents"] += billed
        prov = str(line.get("provider_npi") or line.get("provider_name") or "unknown").strip() or "unknown"
        ep["providers"][prov] = int(ep["providers"].get(prov, 0)) + billed
        code = str(line.get("code") or "").strip()
        if code and code not in ep["codes"]:
            ep["codes"].append(code)
    ep_list = []
    for _, ep in sorted(episodes.items(), key=lambda kv: (-(kv[1]["total_billed_cents"]), kv[0])):
        providers = [{"provider": k, "billed_cents": v} for k, v in sorted(ep["providers"].items(), key=lambda x: (-x[1], x[0]))]
        ep_list.append({**ep, "providers": providers, "provider_count": len(providers)})
    return {
        "ok": len(issues) == 0,
        "issue_count": len(issues),
        "issues": issues,
        "episode_count": len(ep_list),
        "total_billed_cents": total,
        "episodes": ep_list,
        "next_step": "review_episode_totals" if ep_list else "provide_itemized_lines",
        "disclaimer": "Informational only; episode grouping depends on provided fields and requires human review.",
    }
