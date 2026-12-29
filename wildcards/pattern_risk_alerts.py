"""#W8: Repeat-pattern risk alerts from pseudonymized ledger + conflicts."""
from __future__ import annotations

from typing import Any, Dict, List

from .pattern_ledger import aggregate_patterns


def build_risk_alerts(records: List[Dict[str, Any]], min_flag_count: int = 2, min_high_severity: int = 1) -> Dict[str, Any]:
    agg = aggregate_patterns(records)
    alerts = []
    for ent in agg.get("entities", []):
        reasons = []
        if int(ent.get("flag_count", 0)) >= min_flag_count:
            reasons.append("repeat_flags")
        if int(ent.get("high_severity", 0)) >= min_high_severity:
            reasons.append("high_severity_present")
        if reasons:
            alerts.append({
                "entity_hash": ent.get("entity_hash"),
                "role": ent.get("role"),
                "flag_count": ent.get("flag_count"),
                "high_severity": ent.get("high_severity"),
                "reasons": reasons,
                "top_statutes": ent.get("top_statutes", []),
            })
    alerts.sort(key=lambda a: (-len(a["reasons"]), -int(a["flag_count"]), str(a["entity_hash"])))
    return {
        "schema_version": "1.0",
        "entity_count": agg.get("entity_count", 0),
        "alert_count": len(alerts),
        "alerts": alerts,
    }
