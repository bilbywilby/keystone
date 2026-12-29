"""#M3-2: Aggregate audit findings into a dashboard summary (UI contract)."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


_SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def _severity(value: object) -> str:
    s = str(value or "info").lower().strip()
    return s if s in _SEVERITY_ORDER else "info"


def _finding_id(raw: Dict[str, Any], index: int) -> str:
    fid = str(raw.get("id") or "").strip()
    return fid or f"finding-{index + 1}"


def summarize_findings(findings: Iterable[Dict[str, Any]], claim_id_hash: str = "UNKNOWN") -> Dict[str, Any]:
    """Build a deterministic dashboard summary from normalized findings.

    Each finding may contain: id, statute, severity, template_id, evidence, summary.
    No PII should be passed in; claim_id_hash must be pseudonymized.
    """
    items: List[Dict[str, Any]] = []
    statutes: Dict[str, int] = {}
    severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
    invalid = 0
    for index, raw in enumerate(findings):
        if not isinstance(raw, dict):
            invalid += 1
            continue
        evidence = raw.get("evidence")
        item = {
            "id": _finding_id(raw, index),
            "statute": str(raw.get("statute") or "UNKNOWN"),
            "severity": _severity(raw.get("severity")),
            "template_id": str(raw.get("template_id") or ""),
            "evidence_count": len(evidence) if isinstance(evidence, list) else 0,
            "summary": str(raw.get("summary") or raw.get("plain_summary") or "").strip(),
        }
        items.append(item)
        statutes[item["statute"]] = statutes.get(item["statute"], 0) + 1
        severity_counts[item["severity"]] += 1

    items.sort(key=lambda x: (_SEVERITY_ORDER.get(x["severity"], 9), x["statute"], x["id"]))
    next_action = None
    for item in items:
        if item["severity"] in ("critical", "high", "medium"):
            next_action = {
                "finding_id": item["id"],
                "statute": item["statute"],
                "template_id": item["template_id"] or None,
                "severity": item["severity"],
            }
            break

    review_status = "clear"
    if severity_counts["critical"] or severity_counts["high"]:
        review_status = "action_required"
    elif severity_counts["medium"]:
        review_status = "review_recommended"
    elif items:
        review_status = "informational"

    return {
        "schema_version": "1.1",
        "claim_id_hash": str(claim_id_hash or "UNKNOWN"),
        "total_flags": len(items),
        "high_severity": severity_counts["high"] + severity_counts["critical"],
        "severity_counts": severity_counts,
        "statutes": [{"statute": k, "count": statutes[k]} for k in sorted(statutes)],
        "next_action": next_action,
        "review_status": review_status,
        "invalid_items": invalid,
        "findings": items,
    }
