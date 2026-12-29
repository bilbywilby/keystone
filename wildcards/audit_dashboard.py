"""#M3-2: Aggregate audit findings into a dashboard summary (UI contract)."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


_SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}


def _severity(value: object) -> str:
    s = str(value or "info").lower().strip()
    return s if s in _SEVERITY_ORDER else "info"


def summarize_findings(findings: Iterable[Dict[str, Any]], claim_id_hash: str = "UNKNOWN") -> Dict[str, Any]:
    """Build a deterministic dashboard summary from normalized findings.

    Each finding may contain: id, statute, severity, template_id, evidence.
    No PII should be passed in; claim_id_hash must be pseudonymized.
    """
    items: List[Dict[str, Any]] = []
    statutes: Dict[str, int] = {}
    severity_counts = {"high": 0, "medium": 0, "low": 0, "info": 0}
    for raw in findings:
        if not isinstance(raw, dict):
            continue
        item = {
            "id": str(raw.get("id") or ""),
            "statute": str(raw.get("statute") or "UNKNOWN"),
            "severity": _severity(raw.get("severity")),
            "template_id": str(raw.get("template_id") or ""),
            "evidence_count": len(raw.get("evidence") or []) if isinstance(raw.get("evidence"), list) else 0,
        }
        items.append(item)
        statutes[item["statute"]] = statutes.get(item["statute"], 0) + 1
        severity_counts[item["severity"]] += 1

    items.sort(key=lambda x: (_SEVERITY_ORDER.get(x["severity"], 9), x["statute"], x["id"]))
    next_action = None
    for item in items:
        if item["severity"] in ("high", "medium"):
            next_action = {
                "finding_id": item["id"],
                "statute": item["statute"],
                "template_id": item["template_id"] or None,
            }
            break

    return {
        "schema_version": "1.0",
        "claim_id_hash": claim_id_hash,
        "total_flags": len(items),
        "high_severity": severity_counts["high"],
        "severity_counts": severity_counts,
        "statutes": [{"statute": k, "count": statutes[k]} for k in sorted(statutes)],
        "next_action": next_action,
        "findings": items,
    }
